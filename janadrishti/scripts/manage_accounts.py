"""Local administrative CLI for creating, listing, and rotating Janadrishti account credentials securely."""

import argparse
import getpass
import os
import secrets
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
os.chdir(BACKEND_DIR)
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from app.auth.utils import get_password_hash, normalize_email, verify_password  # noqa: E402
from app.database import Base, SessionLocal, engine, ensure_schema_upgrades  # noqa: E402
from app.models import AuditLog, User  # noqa: E402
from app.schemas import COMPROMISED_PASSWORDS, _validate_strong_password  # noqa: E402

COMPROMISED_DEFAULTS = tuple(sorted(COMPROMISED_PASSWORDS))


def _prompt_password(email_hint: str | None = None) -> str:
    p1 = getpass.getpass("Enter new password (min 8 chars, 15+ recommended): ")
    p2 = getpass.getpass("Confirm new password: ")
    if p1 != p2:
        raise ValueError("Passwords do not match.")
    return _validate_strong_password(p1, email_hint=email_hint)


def cmd_list() -> int:
    db = SessionLocal()
    try:
        users = db.query(User).order_by(User.id.asc()).all()
        print(f"Found {len(users)} user(s):")
        for u in users:
            print(f"  ID={u.id} | role={u.role} | modC={bool(u.file_analytics_authorized)} | email={u.email}")
        return 0
    finally:
        db.close()


def cmd_set_password(email: str, random_pw: bool = False) -> int:
    clean_email = normalize_email(email)
    db = SessionLocal()
    try:
        user = db.query(User).filter(func.lower(func.trim(User.email)) == clean_email).first()
        if not user:
            print(f"Error: Account '{email}' not found.")
            return 1
        if random_pw:
            new_pw = f"Jd#{secrets.token_urlsafe(16)}9A"
        else:
            new_pw = _prompt_password(email_hint=user.email)
        user.password = get_password_hash(new_pw)
        user.must_change_password = False
        user.token_valid_after_ts = time.time()
        db.add(user)
        db.add(AuditLog(user_id=user.id, action="CLI_PASSWORD_ROTATED"))
        db.commit()
        print(f"Password updated securely for {user.email} ({user.role}).")
        return 0
    except ValueError as exc:
        print(f"Validation error: {exc}")
        return 1
    finally:
        db.close()


def cmd_create_account(name: str, email: str, role: str, file_analytics: bool) -> int:
    clean_role = role.strip().upper()
    if clean_role not in ("CITIZEN", "OFFICER", "OVERSIGHT_OFFICER", "ADMIN"):
        print("Error: Invalid role. Allowed: CITIZEN, OFFICER, OVERSIGHT_OFFICER, ADMIN.")
        return 1
    clean_email = normalize_email(email)
    if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        print("Error: Invalid email format.")
        return 1
    db = SessionLocal()
    try:
        if db.query(User).filter(func.lower(func.trim(User.email)) == clean_email).first():
            print(f"Error: Email '{clean_email}' already exists.")
            return 1
        new_pw = _prompt_password(email_hint=clean_email)
        user = User(
            name=name.strip(),
            email=clean_email,
            password=get_password_hash(new_pw),
            role=clean_role,
            file_analytics_authorized=bool(file_analytics and clean_role in ("OFFICER", "OVERSIGHT_OFFICER")),
            language_preference="kn" if clean_role == "CITIZEN" else "en",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        db.add(AuditLog(user_id=user.id, action=f"CLI_PROVISION_{clean_role}"))
        db.commit()
        print(f"Created {clean_role} account cleanly (ID={user.id}, email={user.email}).")
        return 0
    except IntegrityError:
        db.rollback()
        print(f"Error: Duplicate email '{clean_email}' rejected by database uniqueness constraint.")
        return 1
    except ValueError as exc:
        print(f"Validation error: {exc}")
        return 1
    finally:
        db.close()


def cmd_rotate_exposed() -> int:
    db = SessionLocal()
    rotated = []
    try:
        users = db.query(User).all()
        for u in users:
            if any(verify_password(bad, u.password) for bad in COMPROMISED_DEFAULTS):
                fresh = secrets.token_urlsafe(18) + "A1"
                u.password = get_password_hash(fresh)
                u.token_valid_after_ts = time.time()
                db.add(u)
                db.add(AuditLog(user_id=u.id, action="CLI_ROTATED_COMPROMISED_DEFAULT"))
                rotated.append(f"{u.email} ({u.role})")
        db.commit()
        if rotated:
            print("Rotated exposed default credentials for active accounts:")
            for entry in rotated:
                print(f"  - {entry}")
            print("Use 'scripts/manage_accounts.py set-password --email <email>' locally to assign your own private password.")
        else:
            print("No active accounts use previously exposed default passwords.")
        return 0
    finally:
        db.close()


def main() -> int:
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)

    parser = argparse.ArgumentParser(description="Janadrishti Local Account & Credential Security CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List existing accounts without exposing credentials")

    p_set = sub.add_parser("set-password", help="Interactively set or rotate an account password securely")
    p_set.add_argument("--email", required=True)
    p_set.add_argument("--random", action="store_true", help="Assign a high-entropy random password")

    p_create = sub.add_parser("create-account", help="Provision Citizen, Oversight Officer, or Admin account locally")
    p_create.add_argument("--name", required=True)
    p_create.add_argument("--email", required=True)
    p_create.add_argument("--role", required=True, choices=["CITIZEN", "OFFICER", "OVERSIGHT_OFFICER", "ADMIN"])
    p_create.add_argument("--file-analytics", action="store_true", help="Grant Module C clearance (Officers only)")

    sub.add_parser("rotate-exposed", help="Rotate any accounts still using previously exposed demo passwords")

    args = parser.parse_args()
    if args.cmd == "list":
        return cmd_list()
    if args.cmd == "set-password":
        return cmd_set_password(args.email, random_pw=args.random)
    if args.cmd == "create-account":
        return cmd_create_account(args.name, args.email, args.role, args.file_analytics)
    if args.cmd == "rotate-exposed":
        return cmd_rotate_exposed()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
