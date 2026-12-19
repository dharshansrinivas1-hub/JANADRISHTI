"""Database preflight, non-destructive schema upgrade, and idempotent seed helper for Janadrishti launcher."""

import contextlib
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
os.chdir(BACKEND_DIR)
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import text  # noqa: E402
from app.config import settings  # noqa: E402
from app.database import Base, SessionLocal, engine, ensure_schema_upgrades  # noqa: E402
from app.seed_data import seed_db  # noqa: E402


def _redacted_db_info(url: str) -> dict:
    parsed = urlparse(url)
    scheme = (parsed.scheme or "sqlite").split("+")[0].lower()
    if scheme == "sqlite":
        return {"backend": "sqlite", "target": url.replace("sqlite:///", ""), "host": "local-file", "port": None}
    return {
        "backend": scheme,
        "host": parsed.hostname or "127.0.0.1",
        "port": parsed.port or (3306 if scheme == "mysql" else None),
        "database": (parsed.path or "").lstrip("/"),
    }


def _count_existing_records(db) -> dict:
    counts = {}
    for table in ("users", "services", "grievances", "rti_requests", "service_applications"):
        try:
            counts[table] = int(db.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() or 0)
        except Exception:
            counts[table] = 0
    return counts


def main() -> int:
    os.chdir(BACKEND_DIR)
    info = _redacted_db_info(settings.DATABASE_URL)

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        print(json.dumps({
            "ok": False,
            "stage": "connect",
            "db": info,
            "error": str(exc).splitlines()[0],
        }))
        return 2

    try:
        with contextlib.redirect_stdout(sys.stderr):
            Base.metadata.create_all(bind=engine)
            ensure_schema_upgrades(engine)
            seed_db()

        db = SessionLocal()
        try:
            counts = _count_existing_records(db)
        finally:
            db.close()

        print(json.dumps({
            "ok": True,
            "db": info,
            "counts": counts,
        }))
        return 0
    except Exception as exc:
        print(json.dumps({
            "ok": False,
            "stage": "migrate_or_seed",
            "db": info,
            "error": str(exc).splitlines()[0],
        }))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
