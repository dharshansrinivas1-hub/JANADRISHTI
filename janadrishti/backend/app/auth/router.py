import secrets
import time as _time
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
import jwt
from jwt import PyJWTError as JWTError
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import AuditLog, PasswordResetToken, RevokedToken, User
from app.schemas import (
    ForgotPasswordRequest,
    PasswordChangeRequest,
    ResetPasswordRequest,
    Token,
    UserCreate,
    UserResponse,
    UserUpdate,
    _validate_strong_password,
)
from app.auth.utils import (
    create_access_token,
    get_current_user,
    get_password_hash,
    hash_reset_token,
    normalize_email,
    oauth2_scheme,
    verify_password,
)
from app.auth.email_service import send_password_reset_email
from app.config import settings
from app.security import SlidingWindowRateLimiter

router = APIRouter(prefix="/auth", tags=["Authentication"])

# Per-(IP, email) failed-login throttling
failed_login_limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=60)
register_rate_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
password_change_limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=300)
forgot_password_limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=300)


def _conflict_from_integrity_error(exc: IntegrityError) -> HTTPException:
    msg = str(exc).lower()
    if "mobile" in msg:
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Mobile number already registered",
            headers={"X-Error-Code": "MOBILE_ALREADY_EXISTS"},
        )
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Email already registered",
        headers={"X-Error-Code": "EMAIL_ALREADY_EXISTS"},
    )


@router.post("/register", response_model=UserResponse)
def register(user_in: UserCreate, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "anonymous"
    register_rate_limiter.check(f"reg:{client_ip}")

    clean_email = normalize_email(str(user_in.email))
    db_user = db.query(User).filter(func.lower(func.trim(User.email)) == clean_email).first()
    if db_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
            headers={"X-Error-Code": "EMAIL_ALREADY_EXISTS"},
        )

    if user_in.mobile_number:
        mob_user = db.query(User).filter(User.mobile_number == user_in.mobile_number).first()
        if mob_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Mobile number already registered",
                headers={"X-Error-Code": "MOBILE_ALREADY_EXISTS"},
            )

    hashed_password = get_password_hash(user_in.password)
    new_user = User(
        name=user_in.name.strip(),
        email=clean_email,
        mobile_number=user_in.mobile_number,
        password=hashed_password,
        role="CITIZEN",
        file_analytics_authorized=False,
        must_change_password=False,
        language_preference=user_in.language_preference,
    )
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _conflict_from_integrity_error(exc)
    db.refresh(new_user)

    db.add(AuditLog(user_id=new_user.id, action="REGISTER"))
    db.commit()
    return new_user


@router.post("/login", response_model=Token)
def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "anonymous"
    clean_email = normalize_email(form_data.username)
    throttle_key = f"login:{client_ip}:{clean_email}"

    try:
        if len(failed_login_limiter._hits[throttle_key]) >= failed_login_limiter.max_requests:
            failed_login_limiter.check(throttle_key)
    except HTTPException:
        db.add(AuditLog(user_id=None, action="LOGIN_RATE_LIMITED"))
        db.commit()
        raise

    user = db.query(User).filter(func.lower(func.trim(User.email)) == clean_email).first()
    if not user or not verify_password(form_data.password, user.password):
        db.add(AuditLog(user_id=None, action="LOGIN_FAILED"))
        db.commit()
        try:
            failed_login_limiter.check(throttle_key)
        except HTTPException:
            db.add(AuditLog(user_id=None, action="LOGIN_RATE_LIMITED"))
            db.commit()
            raise
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect email or password",
        )

    failed_login_limiter._hits.pop(throttle_key, None)
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email, "role": user.role},
        expires_delta=access_token_expires,
    )

    db.add(AuditLog(user_id=user.id, action="LOGIN"))
    db.commit()
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/profile", response_model=UserResponse)
def get_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/profile", response_model=UserResponse)
def update_profile(
    user_in: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_in.role is not None:
        db.add(AuditLog(user_id=current_user.id, action="BLOCKED_SELF_ROLE_CHANGE"))
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Users cannot modify their own role.",
        )

    if user_in.name is not None:
        current_user.name = user_in.name.strip()

    if user_in.email is not None:
        target_email = normalize_email(str(user_in.email))
        if target_email != normalize_email(current_user.email):
            existing = (
                db.query(User)
                .filter(func.lower(func.trim(User.email)) == target_email, User.id != current_user.id)
                .first()
            )
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email already registered",
                    headers={"X-Error-Code": "EMAIL_ALREADY_EXISTS"},
                )
            current_user.email = target_email

    if "mobile_number" in user_in.model_fields_set:
        if user_in.mobile_number:
            mob_existing = (
                db.query(User)
                .filter(User.mobile_number == user_in.mobile_number, User.id != current_user.id)
                .first()
            )
            if mob_existing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Mobile number already registered",
                    headers={"X-Error-Code": "MOBILE_ALREADY_EXISTS"},
                )
        current_user.mobile_number = user_in.mobile_number

    if user_in.language_preference is not None:
        current_user.language_preference = user_in.language_preference

    db.add(current_user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _conflict_from_integrity_error(exc)
    db.refresh(current_user)

    db.add(AuditLog(user_id=current_user.id, action="UPDATE_PROFILE"))
    db.commit()
    return current_user


@router.post("/logout")
def logout(
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke active JWT server-side so logged-out tokens cannot be replayed."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        jti = payload.get("jti")
        exp = payload.get("exp")
        if jti and not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
            exp_dt = datetime.fromtimestamp(exp, tz=timezone.utc) if exp else None
            db.add(RevokedToken(jti=jti, user_id=current_user.id, expires_at=exp_dt))
    except JWTError:
        pass

    db.add(AuditLog(user_id=current_user.id, action="LOGOUT"))
    db.commit()
    return {"message": "Logged out successfully"}


@router.post("/change-password")
def change_password(
    req: PasswordChangeRequest,
    request: Request,
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "anonymous"
    throttle_key = f"pwchg:{current_user.id}:{client_ip}"
    try:
        if len(password_change_limiter._hits[throttle_key]) >= password_change_limiter.max_requests:
            password_change_limiter.check(throttle_key)
    except HTTPException:
        db.add(AuditLog(user_id=current_user.id, action="PASSWORD_CHANGE_RATE_LIMITED"))
        db.commit()
        raise

    if not verify_password(req.current_password, current_user.password):
        db.add(AuditLog(user_id=current_user.id, action="PASSWORD_CHANGE_FAILED"))
        db.commit()
        try:
            password_change_limiter.check(throttle_key)
        except HTTPException:
            db.add(AuditLog(user_id=current_user.id, action="PASSWORD_CHANGE_RATE_LIMITED"))
            db.commit()
            raise
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
            headers={"X-Error-Code": "INCORRECT_CURRENT_PASSWORD"},
        )

    try:
        _validate_strong_password(req.new_password, email_hint=current_user.email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    if verify_password(req.new_password, current_user.password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
            headers={"X-Error-Code": "NEW_PASSWORD_SAME_AS_CURRENT"},
        )

    password_change_limiter._hits.pop(throttle_key, None)

    now_utc = datetime.now(timezone.utc)
    now_ts = _time.time()
    current_user.password = get_password_hash(req.new_password)
    current_user.must_change_password = False
    current_user.token_valid_after_ts = now_ts
    db.add(current_user)

    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == current_user.id,
        PasswordResetToken.used_at.is_(None),
    ).update({"used_at": now_utc})

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        jti = payload.get("jti")
        exp = payload.get("exp")
        if jti and not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
            exp_dt = datetime.fromtimestamp(exp, tz=timezone.utc) if exp else None
            db.add(RevokedToken(jti=jti, user_id=current_user.id, expires_at=exp_dt))
    except JWTError:
        pass

    db.add(AuditLog(user_id=current_user.id, action="PASSWORD_CHANGED"))
    db.commit()
    return {
        "message": "Password updated successfully. Please sign in again.",
        "message_code": "PASSWORD_CHANGED_SUCCESS",
    }


@router.get("/password-reset-status")
def get_password_reset_status():
    """Report truthfully whether outbound email delivery is configured."""
    return {
        "email_delivery_configured": settings.is_email_delivery_configured(),
        "reset_token_ttl_minutes": 15,
    }


@router.post("/forgot-password")
def forgot_password(
    req: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "anonymous"
    clean_email = normalize_email(str(req.email))
    forgot_password_limiter.check(f"forgot:{client_ip}")
    forgot_password_limiter.check(f"forgot_email:{clean_email}")

    if not settings.is_email_delivery_configured():
        return {
            "email_delivery_configured": False,
            "message_code": "FORGOT_PASSWORD_EMAIL_NOT_CONFIGURED",
            "message": (
                "Email delivery is not configured on this server. "
                "Please contact an authorized system administrator for verified password recovery."
            ),
        }

    user = db.query(User).filter(func.lower(func.trim(User.email)) == clean_email).first()
    if user:
        now_utc = datetime.now(timezone.utc)
        db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.purpose == "SELF_RESET",
            PasswordResetToken.used_at.is_(None),
        ).update({"used_at": now_utc})

        raw_token = secrets.token_urlsafe(32)
        token_hash = hash_reset_token(raw_token)
        rec = PasswordResetToken(
            token_hash=token_hash,
            user_id=user.id,
            purpose="SELF_RESET",
            expires_at=now_utc + timedelta(minutes=15),
        )
        db.add(rec)
        db.add(AuditLog(user_id=user.id, action="PASSWORD_RESET_REQUESTED"))
        db.commit()
        try:
            send_password_reset_email(user.email, raw_token, expires_minutes=15)
        except Exception:
            # Never disclose email lookup/SMTP failure details to unauthenticated callers
            pass

    return {
        "email_delivery_configured": True,
        "message_code": "FORGOT_PASSWORD_GENERIC_SENT",
        "message": "If an account exists for that email address, single-use reset instructions have been sent.",
    }


@router.post("/reset-password")
def reset_password_with_token(
    req: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "anonymous"
    forgot_password_limiter.check(f"reset:{client_ip}")

    token_digest = hash_reset_token(req.token.strip())
    rec = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == token_digest).first()
    now_utc = datetime.now(timezone.utc)

    if not rec or rec.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset token is invalid or has already been used.",
            headers={"X-Error-Code": "RESET_TOKEN_INVALID"},
        )

    exp = rec.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now_utc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset token has expired.",
            headers={"X-Error-Code": "RESET_TOKEN_EXPIRED"},
        )

    user = db.query(User).filter(User.id == rec.user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token is invalid.")

    try:
        _validate_strong_password(req.new_password, email_hint=user.email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    user.password = get_password_hash(req.new_password)
    user.must_change_password = False
    user.token_valid_after_ts = _time.time()
    rec.used_at = now_utc

    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used_at.is_(None),
        PasswordResetToken.id != rec.id,
    ).update({"used_at": now_utc})

    db.add(user)
    db.add(rec)
    db.add(AuditLog(user_id=user.id, action="PASSWORD_RESET_COMPLETED"))
    db.commit()

    return {
        "message": "Password reset successfully. Please sign in with your new password.",
        "message_code": "PASSWORD_RESET_SUCCESS",
    }
