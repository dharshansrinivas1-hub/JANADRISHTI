#!/usr/bin/env python3
"""Phase 5 Quantitative Methodology Verification & Weight Sensitivity Evaluation Runner."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth.utils import get_password_hash
from app.database import Base, ensure_schema_upgrades
from app.models import Service, User
from app.services.indicator_pipeline import recalculate_transparency_indicators
from app.services.synthetic_generator import seed_reproducible_synthetic_bundle
from app.services.transparency_engine import (
    compute_transparency_index_report,
    compute_weight_sensitivity_analysis,
    get_historical_comparison,
)


def main() -> int:
    eval_db = Path("/tmp/janadrishti_phase5_eval.db")
    if eval_db.exists():
        eval_db.unlink()

    engine = create_engine(f"sqlite:///{eval_db}", connect_args={"check_same_thread": False})
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)

    db = SessionLocal()
    try:
        u = User(
            id=1,
            name="Eval Officer",
            email="eval@sakala.gov.in",
            password=get_password_hash("EvalP5#Secure1"),
            role="OVERSIGHT_OFFICER",
            file_analytics_authorized=True,
        )
        db.add(u)
        db.add_all([
            Service(service_name="Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=7, description="Income cert"),
            Service(service_name="Khata Transfer (ಖಾತಾ ವರ್ಗಾವಣೆ)", department="Revenue Department", sakala_deadline_days=30, description="Khata"),
            Service(service_name="Caste Certificate (ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=21, description="Caste cert"),
            Service(service_name="Building Plan Sanction (ಕಟ್ಟಡ ನಕ್ಷೆ ಮಂಜೂರಾತಿ)", department="Municipal Administration", sakala_deadline_days=30, description="Building"),
            Service(service_name="Driving License (ಚಾಲನಾ ಪರವಾನಗಿ)", department="Transport Department", sakala_deadline_days=30, description="DL"),
        ])
        db.commit()

        seed_stats = seed_reproducible_synthetic_bundle(db, owner_user_id=1, seed=20261209)
        r_q3 = recalculate_transparency_indicators(db, period_label="2026-Q3", source_classification="SYNTHETIC_DEMONSTRATION", force=True)
        r_q4 = recalculate_transparency_indicators(db, period_label="2026-Q4", source_classification="SYNTHETIC_DEMONSTRATION", force=True)

        rep_q4 = compute_transparency_index_report(db, period="2026-Q4", source_classification="SYNTHETIC_DEMONSTRATION")
        hist = get_historical_comparison(db, period="2026-Q4", previous_period="2026-Q3", source_classification="SYNTHETIC_DEMONSTRATION")
        sens = compute_weight_sensitivity_analysis(db, period="2026-Q4", source_classification="SYNTHETIC_DEMONSTRATION")
        no_data_check = compute_transparency_index_report(db, period="2025-Q1", source_classification="SYNTHETIC_DEMONSTRATION")

        bench_row = next(o for o in rep_q4["by_office"] if o["office_code"] == "SYN-OFF-01")
        out = {
            "seed_stats": seed_stats,
            "recalculation": {"2026-Q3": r_q3, "2026-Q4": r_q4},
            "known_benchmark_office": {
                "office": bench_row["office_name"],
                "sample_size": bench_row["sample_size"],
                "raw_indicators": bench_row["raw_indicators"],
                "raw_values": bench_row["raw_values"],
                "score": bench_row["score"],
                "risk_classification": bench_row["risk_classification"],
                "coverage_pct": bench_row["data_coverage_pct"],
            },
            "overall_2026_Q4": rep_q4["overall"],
            "historical_comparison_q3_vs_q4": {
                "comparable": hist["comparable"],
                "score_delta": hist["score_delta"],
                "coverage_delta": hist["coverage_delta"],
                "indicator_deltas": hist["indicator_deltas"],
            },
            "weight_sensitivity": sens["profiles"],
            "no_data_empty_period_check": {
                "no_data": no_data_check["no_data"],
                "message": no_data_check["message"],
            },
        }
        print(json.dumps(out, indent=2, ensure_ascii=False))
    finally:
        db.close()
        engine.dispose()
        if eval_db.exists():
            eval_db.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
