#!/usr/bin/env python3
"""Janadrishti Backup, Integrity Verification, Retention & Non-Destructive Restore Utility."""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT_DIR / "backend" / "janadrishti.db"
BACKUP_DIR = ROOT_DIR / "backups"
MANIFEST_PATH = BACKUP_DIR / "manifest.json"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sqlite_integrity(db_path: Path) -> dict:
    conn = sqlite3.connect(str(db_path))
    try:
        chk = conn.execute("PRAGMA integrity_check").fetchone()[0]
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]
        counts = {}
        for tbl in tables:
            counts[tbl] = int(conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0])
        return {"integrity_check": chk, "table_count": len(tables), "total_rows": sum(counts.values()), "counts": counts}
    finally:
        conn.close()


def create_verified_backup(source_db: Path, tag: str = "manual", keep_auto: int = 10) -> dict:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = BACKUP_DIR / f"janadrishti_{tag}_{ts}.db"

    # Safe online SQLite backup API (consistent even while server reads/writes)
    src = sqlite3.connect(str(source_db))
    dst = sqlite3.connect(str(dest))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    digest = _sha256(dest)
    integ = verify_sqlite_integrity(dest)

    # Non-destructive restore verification in temporary file
    with tempfile.TemporaryDirectory() as tmpd:
        restore_test = Path(tmpd) / "restore_verify.db"
        b_conn = sqlite3.connect(str(dest))
        r_conn = sqlite3.connect(str(restore_test))
        try:
            b_conn.backup(r_conn)
        finally:
            r_conn.close()
            b_conn.close()
        restore_integ = verify_sqlite_integrity(restore_test)
        restore_ok = restore_integ["integrity_check"] == "ok" and restore_integ["table_count"] == integ["table_count"]

    # Retention rotation for automated backups only (never deletes pre_phase* or baseline snapshots)
    auto_files = sorted(BACKUP_DIR.glob("janadrishti_auto_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    pruned = []
    for old_f in auto_files[keep_auto:]:
        old_f.unlink()
        pruned.append(old_f.name)

    entry = {
        "filename": dest.name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "tag": tag,
        "size_bytes": dest.stat().st_size,
        "sha256": digest,
        "integrity_check": integ["integrity_check"],
        "table_count": integ["table_count"],
        "total_rows": integ["total_rows"],
        "non_destructive_restore_verified": restore_ok,
        "pruned_old_auto_backups": pruned,
    }
    manifest = json.loads(MANIFEST_PATH.read_text()) if MANIFEST_PATH.exists() else {"backups": []}
    manifest["backups"].append(entry)
    manifest["last_updated"] = entry["created_at"]
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return entry


def main() -> None:
    parser = argparse.ArgumentParser(description="Create and verify a Janadrishti database backup.")
    parser.add_argument("--source", default=str(DEFAULT_DB))
    parser.add_argument("--tag", default="auto")
    parser.add_argument("--keep-auto", type=int, default=10)
    args = parser.parse_args()
    res = create_verified_backup(Path(args.source), tag=args.tag, keep_auto=args.keep_auto)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
