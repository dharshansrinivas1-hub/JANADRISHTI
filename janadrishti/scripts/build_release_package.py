#!/usr/bin/env python3
"""Build a sanitized academic release ZIP package for Janadrishti.

Strictly excludes:
- .env secrets, API keys, passwords, private DB files (*.db, *.sqlite, backups/*)
- node_modules, __pycache__, .git, logs, temporary caches, dist artifacts
- Unverified personal files or scratch data
Verifies zero secret leakage inside the generated archive before completing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT_DIR / "release"

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "backups",
    "logs",
    "dist",
    "release",
    ".pids",
}

EXCLUDED_FILES = {
    ".env",
    ".env.local",
    ".env.production",
    ".DS_Store",
}

EXCLUDED_EXTS = {".db", ".sqlite", ".sqlite3", ".pyc", ".pyo", ".log", ".bak", ".zip", ".map", ".pem", ".key"}

SECRET_PATTERNS = [
    re.compile(r"AIza(?![0-9A-Za-z\-_]*(?:Dummy|FakeTest))[0-9A-Za-z\-_]{20,}"),
    re.compile(r"SECRET_KEY\s*=\s*(?!\$\{|<|\s*change)[^\s#]{24,}"),
]


def should_include(rel_path: Path) -> bool:
    if any(part in EXCLUDED_DIRS for part in rel_path.parts):
        return False
    if rel_path.name in EXCLUDED_FILES or rel_path.name.startswith(".env.") and rel_path.name != ".env.example":
        return False
    if rel_path.suffix.lower() in EXCLUDED_EXTS:
        return False
    return True


def build_release(out_dir: Path, version: str = "v1.0.0-academic") -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_ver = re.sub(r"[^A-Za-z0-9.\-_]", "_", version)
    zip_path = out_dir / f"janadrishti_{safe_ver}_{ts}.zip"

    included_files: list[str] = []
    excluded_count = 0
    secret_hits: list[str] = []

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fpath in sorted(ROOT_DIR.rglob("*")):
            if not fpath.is_file():
                continue
            rel = fpath.relative_to(ROOT_DIR)
            if not should_include(rel):
                excluded_count += 1
                continue
            if fpath.suffix.lower() in {".py", ".js", ".jsx", ".json", ".md", ".yml", ".yaml", ".conf", ".sh", ".command", ".txt"}:
                txt = fpath.read_text(encoding="utf-8", errors="ignore")
                for pat in SECRET_PATTERNS:
                    if pat.search(txt):
                        secret_hits.append(str(rel))
            zf.write(fpath, arcname=f"janadrishti/{rel.as_posix()}")
            included_files.append(rel.as_posix())

    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    import importlib.metadata as md
    import sys as _sys
    deps = {}
    for pkg in ("fastapi", "sqlalchemy", "alembic", "PyJWT", "pydantic", "google-genai", "scikit-learn", "fpdf2", "python-docx"):
        try:
            deps[pkg] = md.version(pkg)
        except Exception:
            pass
    manifest = {
        "version": version,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "archive": zip_path.name,
        "size_bytes": zip_path.stat().st_size,
        "sha256": digest,
        "python_version": _sys.version.split()[0],
        "alembic_head": "010_user_security_password_management" if version not in ("v1.0.0-academic", "v1.0.1-academic") else ("009_translation_management_ai" if version == "v1.0.1-academic" else "008_phase9_privacy_security"),
        "key_dependencies": deps,
        "included_file_count": len(included_files),
        "excluded_file_count": excluded_count,
        "secret_scan_hits": secret_hits,
        "clean_release": len(secret_hits) == 0,
    }
    (out_dir / "release_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Build sanitized Janadrishti academic release package.")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--version", default="v1.0.0-academic")
    args = parser.parse_args()
    res = build_release(Path(args.out_dir), version=args.version)
    print(json.dumps(res, indent=2))
    if not res["clean_release"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
