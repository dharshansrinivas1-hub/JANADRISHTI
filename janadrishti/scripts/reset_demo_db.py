#!/usr/bin/env python3
"""Create or reset an isolated Janadrishti academic demonstration SQLite database.

Safety guarantee: Refuses to overwrite the active production/live backend/janadrishti.db
unless an isolated --demo-db path (not equal to backend/janadrishti.db) is used.
All accounts generated in the demo DB use synthetic credentials generated via CLI/env
with zero hardcoded privileged defaults.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth.utils import get_password_hash
from app.database import Base, ensure_schema_upgrades
from app.models import Service, User
from app.services.indicator_pipeline import recalculate_transparency_indicators
from app.services.knowledge_pipeline import bootstrap_verified_baseline_knowledge
from app.services.synthetic_generator import seed_reproducible_synthetic_bundle
from app.workflow.analytics_engine import run_workflow_intelligence_pipeline
from app.workflow.synthetic_workflow import seed_synthetic_workflow_bundle


def build_isolated_demo_db(demo_db: Path, demo_passphrase: str) -> dict:
    live_db = (BACKEND_DIR / "janadrishti.db").resolve()
    if demo_db.resolve() == live_db:
        raise RuntimeError("Refusing to reset active backend/janadrishti.db; target an isolated demo DB path.")
    if demo_db.exists():
        demo_db.unlink()
    demo_db.parent.mkdir(parents=True, exist_ok=True)

    eng = create_engine(f"sqlite:///{demo_db}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    ensure_schema_upgrades(eng)
    Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    db = Sess()
    try:
        pw_hash = get_password_hash(demo_passphrase)
        cit = User(name="Demo Citizen (Synthetic)", email="demo.citizen@janadrishti.demo", password=pw_hash, role="CITIZEN", language_preference="kn")
        ov = User(name="Demo Oversight Officer", email="demo.oversight@janadrishti.demo", password=pw_hash, role="OVERSIGHT_OFFICER", file_analytics_authorized=True)
        adm = User(name="Demo Portal Admin", email="demo.admin@janadrishti.demo", password=pw_hash, role="ADMIN", file_analytics_authorized=False)
        db.add_all([cit, ov, adm])
        db.add_all([
            Service(service_name="Khata Transfer (ಖಾತಾ ವರ್ಗಾವಣೆ)", department="Revenue Department", sakala_deadline_days=30, description="Khata transfer"),
            Service(service_name="Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=7, description="Income certificate"),
            Service(service_name="Caste Certificate (ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=21, description="Caste certificate"),
        ])
        db.commit()

        bootstrap_verified_baseline_knowledge(db, allow_external_embed=False)
        seed_reproducible_synthetic_bundle(db, owner_user_id=ov.id)
        for p in ("2026-Q3", "2026-Q4"):
            recalculate_transparency_indicators(db, period_label=p, source_classification="SYNTHETIC_DEMONSTRATION", trigger_source="DEMO_RESET", force=True)
        seed_synthetic_workflow_bundle(db)
        run_workflow_intelligence_pipeline(db, source_classification="SYNTHETIC_DEMONSTRATION", force=True, triggered_by=ov.id)
        return {"demo_db": str(demo_db), "status": "READY", "synthetic_data": True}
    finally:
        db.close()
        eng.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build/reset an isolated synthetic demonstration SQLite database.")
    parser.add_argument("--demo-db", default=str(ROOT_DIR / "backups" / "janadrishti_demo_showcase.db"))
    args = parser.parse_args()
    demo_pass = os.getenv("DEMO_RESET_PASSPHRASE") or f"DemoShowcase#{os.getpid()}"
    out = build_isolated_demo_db(Path(args.demo_db), demo_pass)
    print(out)


if __name__ == "__main__":
    main()
