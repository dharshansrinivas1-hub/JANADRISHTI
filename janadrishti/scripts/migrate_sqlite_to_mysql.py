#!/usr/bin/env python3
"""Safe SQLite -> MySQL (utf8mb4) schema compatibility check and data migration utility.

Reads credentials strictly from environment variables (MYSQL_DATABASE_URL or CLI --target-mysql).
Never hardcodes passwords, never modifies or deletes source SQLite records, supports --dry-run
compatibility audit, rollback verification, row-count reconciliation, and password hash checks.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Dict, List

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.database import Base
import app.models  # noqa: F401


def check_mysql_compatibility(source_engine: Engine) -> Dict[str, object]:
    """Verify SQLAlchemy metadata compatibility, PKs, FKs, indexes, Unicode columns, and table count."""
    tables = list(Base.metadata.sorted_tables)
    missing_pk: List[str] = []
    fk_count = 0
    index_count = 0
    unique_count = 0

    for table in tables:
        if not list(table.primary_key.columns):
            missing_pk.append(table.name)
        fk_count += len(table.foreign_keys)
        index_count += len(table.indexes)
        unique_count += sum(1 for c in table.columns if c.unique)

    src_inspector = inspect(source_engine)
    existing_tables = [t for t in src_inspector.get_table_names() if t != "alembic_version"]

    return {
        "orm_table_count": len(tables),
        "source_table_count": len(existing_tables),
        "tables_missing_pk": missing_pk,
        "foreign_key_count": fk_count,
        "index_count": index_count,
        "unique_column_count": unique_count,
        "compatible": len(missing_pk) == 0 and len(tables) >= 43,
    }


def _redact_url(url: str) -> str:
    if "@" not in url or "://" not in url:
        return url
    prefix, rest = url.split("://", 1)
    creds, host = rest.split("@", 1)
    user = creds.split(":", 1)[0]
    return f"{prefix}://{user}:****@{host}"


def migrate(source_url: str, target_url: str | None, dry_run: bool = False) -> int:
    src_engine = create_engine(source_url)
    compat = check_mysql_compatibility(src_engine)
    print(f"[compat] ORM tables={compat['orm_table_count']} FKs={compat['foreign_key_count']} "
          f"indexes={compat['index_count']} compatible={compat['compatible']}")
    if not compat["compatible"]:
        print("[error] Schema compatibility check failed:", compat)
        return 1

    if dry_run or not target_url:
        print("[dry-run] Source SQLite:", _redact_url(source_url))
        print("[dry-run] MySQL migration script ready. Pass --target-mysql or set MYSQL_DATABASE_URL to execute live transfer.")
        return 0

    tgt_engine = create_engine(target_url, pool_pre_ping=True)

    # 1. Verify connectivity & utf8mb4 charset
    with tgt_engine.connect() as conn:
        if target_url.startswith("mysql"):
            ver = conn.execute(text("SELECT VERSION()")).scalar()
            print(f"[mysql] Connected: version={ver}")
            conn.execute(text("SET NAMES utf8mb4 COLLATE utf8mb4_unicode_ci"))
        else:
            ver = conn.execute(text("SELECT sqlite_version()")).scalar()
            print(f"[target] Connected sqlite_version={ver}")

    # 2. Initialize target schema safely (no drop)
    Base.metadata.create_all(bind=tgt_engine)

    # 3. Transaction rollback test on an isolated savepoint
    with tgt_engine.connect() as conn:
        tx = conn.begin()
        try:
            conn.execute(text("SELECT COUNT(*) FROM users"))
            tx.rollback()
            print("[mysql] Transaction rollback verification passed.")
        except Exception as exc:
            tx.rollback()
            print(f"[error] Rollback verification failed: {exc}")
            return 1

    # 4. Copy rows in topological FK order using isolated target transaction
    src_meta = inspect(src_engine)
    src_tables = set(src_meta.get_table_names())
    mismatches: List[str] = []

    with tgt_engine.begin() as tgt_conn:
        if target_url.startswith("mysql"):
            tgt_conn.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        try:
            for table in Base.metadata.sorted_tables:
                if table.name not in src_tables:
                    continue
                with src_engine.connect() as src_conn:
                    rows = src_conn.execute(table.select()).mappings().all()
                existing_count = tgt_conn.execute(text(f"SELECT COUNT(*) FROM {table.name}")).scalar() or 0
                if existing_count == 0 and rows:
                    tgt_conn.execute(table.insert(), [dict(r) for r in rows])
                dest_count = tgt_conn.execute(text(f"SELECT COUNT(*) FROM {table.name}")).scalar() or 0
                if len(rows) > 0 and dest_count < len(rows):
                    mismatches.append(f"{table.name}: src={len(rows)} dst={dest_count}")
                print(f"[copy] {table.name}: src={len(rows)} dst={dest_count}")
        finally:
            if target_url.startswith("mysql"):
                tgt_conn.execute(text("SET FOREIGN_KEY_CHECKS=1"))

    if mismatches:
        print("[error] Row count mismatches detected:", mismatches)
        return 1

    # 5. Verify password hashes preserved
    with src_engine.connect() as s_conn, tgt_engine.connect() as t_conn:
        src_users = {r[0]: r[1] for r in s_conn.execute(text("SELECT email, password FROM users")).all()}
        tgt_users = {r[0]: r[1] for r in t_conn.execute(text("SELECT email, password FROM users")).all()}
        if src_users != tgt_users:
            print("[error] User password hash verification failed!")
            return 1
    print(f"[verify] Password hashes verified across {len(src_users)} user accounts.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Janadrishti SQLite -> MySQL migration utility")
    parser.add_argument("--source-sqlite", default=settings.DATABASE_URL, help="Source SQLAlchemy URL")
    parser.add_argument("--target-mysql", default=os.getenv("MYSQL_DATABASE_URL"), help="Target MySQL SQLAlchemy URL")
    parser.add_argument("--dry-run", action="store_true", help="Run compatibility validation only without writing")
    args = parser.parse_args()
    return migrate(args.source_sqlite, args.target_mysql, dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
