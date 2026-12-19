import base64
import bcrypt
import hashlib
import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
import jwt
from jwt import PyJWTError as JWTError
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.models import RevokedToken, User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login")

_MOBILE_STRIP_RE = re.compile(r"[\s\-()]+")
_BCRYPT_SHA256_PREFIX = "$jdb2$"


def normalize_email(raw: Optional[str]) -> str:
    """Trim whitespace and normalize email to lowercase for consistent uniqueness."""
    return (raw or "").strip().lower()


def normalize_mobile(raw: Optional[str]) -> Optional[str]:
    """Normalize optional mobile identifier (digits with optional leading +) or None."""
    if raw is None:
        return None
    cleaned = _MOBILE_STRIP_RE.sub("", raw.strip())
    if not cleaned:
        return None
    if cleaned.startswith("+"):
        digits = cleaned[1:]
        if not digits.isdigit() or not (8 <= len(digits) <= 15):
            raise ValueError("Invalid mobile number format.")
        return "+" + digits
    if not cleaned.isdigit() or not (8 <= len(cleaned) <= 15):
        raise ValueError("Invalid mobile number format.")
    return cleaned


def hash_reset_token(raw_token: str) -> str:
    """Return deterministic SHA-256 hex digest of a cryptographically random reset token."""
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def _sha256_b64_digest(plain_password: str) -> bytes:
    """Pre-hash full UTF-8 password bytes cleanly so long passphrases are never truncated at 72 bytes."""
    digest = hashlib.sha256(plain_password.encode("utf-8")).digest()
    return base64.b64encode(digest)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        if not hashed_password:
            return False
        if hashed_password.startswith(_BCRYPT_SHA256_PREFIX):
            raw_bcrypt = hashed_password[len(_BCRYPT_SHA256_PREFIX):].encode("utf-8")
            return bcrypt.checkpw(_sha256_b64_digest(plain_password), raw_bcrypt)
        password_bytes = plain_password.encode("utf-8")
        hashed_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(password_bytes, hashed_bytes)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """Hash passwords and long passphrases without 72-byte bcrypt truncation."""
    digest_bytes = _sha256_b64_digest(password)
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(digest_bytes, salt).decode("utf-8")
    return f"{_BCRYPT_SHA256_PREFIX}{hashed}"


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iat": time.time(), "jti": str(uuid.uuid4())})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")
    return encoded_jwt


async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        email: str = payload.get("sub")
        jti: Optional[str] = payload.get("jti")
        if email is None:
            raise credentials_exception
        if jti and db.query(RevokedToken).filter(RevokedToken.jti == jti).first() is not None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception
    if user.token_valid_after_ts is not None:
        iat = payload.get("iat")
        if iat is None or float(iat) < float(user.token_valid_after_ts):
            raise credentials_exception
    return user


class RoleChecker:
    def __init__(self, allowed_roles: list[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return current_user


# Common Role Access Dependencies
get_citizen_user = RoleChecker(["CITIZEN"])
get_oversight_user = RoleChecker(["OFFICER", "OVERSIGHT_OFFICER"])
get_admin_user = RoleChecker(["ADMIN"])
get_admin_or_oversight_user = RoleChecker(["ADMIN", "OFFICER", "OVERSIGHT_OFFICER"])


def get_file_analytics_user(current_user: User = Depends(get_current_user)) -> User:
    """
    Module C Authorization Guard:
    Restricts confidential file-movement analytics to specifically authorized
    government/oversight users (OFFICER / OVERSIGHT_OFFICER with clearance or explicit file_analytics_authorized flag).
    Ordinary ADMIN privileges do NOT automatically grant access.
    """
    if current_user.role in ("OFFICER", "OVERSIGHT_OFFICER") and bool(current_user.file_analytics_authorized):
        return current_user
    if current_user.role == "ADMIN" and bool(current_user.file_analytics_authorized):
        return current_user
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Confidential file-movement analytics require explicit oversight authorization. Ordinary administrator or unauthorized privileges do not grant access.",
    )
