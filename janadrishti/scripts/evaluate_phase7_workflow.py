"""Reproducible Phase 7 Module C Evaluation Script (20 Known-Answer Scenarios)."""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth.utils import get_password_hash
from app.database import Base, ensure_schema_upgrades
from app.models import Service, User
from app.workflow.analytics_engine import run_workflow_intelligence_pipeline
from app.workflow.synthetic_workflow import seed_synthetic_workflow_bundle

IST = ZoneInfo("Asia/Kolkata")
EVAL_DIR = BACKEND_DIR / "app" / "workflow" / "evaluation"
EVAL_DIR.mkdir(parents=True, exist_ok=True)


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * p * r) / (p + r) if (p + r) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(p, 4),
        "recall": round(r, 4),
        "f1": round(f1, 4),
    }


def main() -> dict:
    eval_db = Path("/tmp/janadrishti_phase7_eval.db")
    if eval_db.exists():
        eval_db.unlink()

    eng = create_engine(f"sqlite:///{eval_db}", connect_args={"check_same_thread": False})
    SessionL = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    Base.metadata.create_all(bind=eng)
    ensure_schema_upgrades(eng)

    db = SessionL()
    try:
        db.add(
            User(
                id=1,
                name="P7 Eval Officer",
                email="eval_p7@sakala.gov.in",
                password=get_password_hash("EvalP7#Secure1"),
                role="OVERSIGHT_OFFICER",
                file_analytics_authorized=True,
            )
        )
        db.add_all([
            Service(service_name="Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=7, description="Inc"),
            Service(service_name="Khata Transfer (ಖಾತಾ ವರ್ಗಾವಣೆ)", department="Revenue Department", sakala_deadline_days=30, description="Khata"),
            Service(service_name="Caste Certificate (ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=21, description="Caste"),
            Service(service_name="Building Plan Sanction (ಕಟ್ಟಡ ನಕ್ಷೆ ಮಂಜೂರಾತಿ)", department="Municipal Administration", sakala_deadline_days=30, description="Build"),
            Service(service_name="Driving License (ಚಾಲನಾ ಪರವಾನಗಿ)", department="Transport Department", sakala_deadline_days=30, description="DL"),
        ])
        db.commit()

        seed_res = seed_synthetic_workflow_bundle(db, seed=20261209)
        gt = seed_res["expected_ground_truth"]
        fixed_now = datetime(2026, 12, 9, 12, 0, tzinfo=IST)

        pipe_res = run_workflow_intelligence_pipeline(
            db,
            source_classification="SYNTHETIC_DEMONSTRATION",
            force=True,
            triggered_by=1,
            reporting_now=fixed_now,
        )
        journeys_by_ref = {j["file_ref_pseudo"]: j for j in pipe_res["journeys"]}

        # 1. Mandatory omission PRF against non-deviation baseline + missing scenarios
        gt_missing = set(gt["missing_mandatory_stage"])
        pred_missing = {
            f for f, j in journeys_by_ref.items()
            if (j["conformance_findings"] or {}).get("missing_mandatory_stages")
        }
        missing_prf = _prf(len(gt_missing & pred_missing), len(pred_missing - gt_missing), len(gt_missing - pred_missing))

        # 2. Reordered mandatory stages PRF
        gt_reordered = set(gt["reordered_mandatory_stage"])
        pred_reordered = {
            f for f, j in journeys_by_ref.items()
            if (j["conformance_findings"] or {}).get("reordered_stages")
        }
        reordered_prf = _prf(len(gt_reordered & pred_reordered), len(pred_reordered - gt_reordered), len(gt_reordered - pred_reordered))

        # 3. Approved exception handling
        gt_exc = set(gt["approved_alternative_path"])
        pred_exc = {f for f, j in journeys_by_ref.items() if j["conformance_status"] == "APPROVED_EXCEPTION"}
        exc_prf = _prf(len(gt_exc & pred_exc), len(pred_exc - gt_exc), len(gt_exc - pred_exc))

        # 4. Pending file detection
        gt_pend = set(gt["pending_no_exit"])
        pred_pend = {f for f, j in journeys_by_ref.items() if j["completion_status"] == "PENDING_IN_STAGE"}
        pend_prf = _prf(len(gt_pend & pred_pend), len(pred_pend - gt_pend), len(gt_pend - pred_pend))

        # 5. Incomplete event log handling
        gt_inc = set(gt["incomplete_event_log"])
        pred_inc = {f for f, j in journeys_by_ref.items() if j["conformance_status"] == "INCOMPLETE_EVENT_LOG"}
        inc_prf = _prf(len(gt_inc & pred_inc), len(pred_inc - gt_inc), len(gt_inc - pred_inc))

        # 6. Parallel & Optional non-deviation accuracy (0 false positives!)
        parallel_conformant = sum(1 for f in gt["parallel_valid"] if journeys_by_ref[f]["conformance_status"] == "CONFORMANT")
        optional_conformant = sum(1 for f in gt["optional_omitted_valid"] if journeys_by_ref[f]["conformance_status"] == "CONFORMANT")
        v1_correct = sum(1 for f in gt["historical_v1_files"] if journeys_by_ref[f]["workflow_version"] == "1.0")

        # 7. Rework detection
        gt_rework = set(gt["authorized_rework_loop"]) | set(gt["unusual_repeated_rework"]) | set(gt["citizen_dependent_hold"])
        pred_rework = {f for f, j in journeys_by_ref.items() if j["rework_count"] > 0}
        rework_prf = _prf(len(gt_rework & pred_rework), len(pred_rework - gt_rework), len(gt_rework - pred_rework))

        # 8. Deterministic duration MAE check on known fixed chains:
        # Check excessive_dwell known sum: 0.5 + (22+k) + 1.5 + 0.5 = 24.5 + k
        abs_errors = []
        for k, f in enumerate(gt["excessive_dwell"]):
            expected_el = 24.5 + k
            actual_el = journeys_by_ref[f]["total_elapsed_days"]
            abs_errors.append(abs(expected_el - actual_el))
        duration_mae = round(sum(abs_errors) / max(1, len(abs_errors)), 6)

        summary = {
            "is_synthetic_benchmark": True,
            "provenance_warning": "All workflow accuracy, conformance PRF, bottleneck, and duration checks below evaluate synthetic multi-scenario logs, NOT live Karnataka eOffice/Seva Sindhu telemetry.",
            "dataset_scale": {
                "offices": seed_res["offices_count"],
                "workflow_definitions": seed_res["workflows_created"],
                "synthetic_files_generated": seed_res["files_generated"],
                "raw_events_generated": seed_res["raw_events_created"],
                "events_valid": pipe_res["summary"]["events_valid"],
                "events_excluded_invalid_or_duplicate": pipe_res["summary"]["events_excluded_invalid"],
                "excluded_reasons": pipe_res["summary"]["excluded_reasons"],
            },
            "known_answer_metrics": {
                "mandatory_stage_omission": missing_prf,
                "reordered_stage_detection": reordered_prf,
                "approved_exception_recognition": exc_prf,
                "pending_open_stage_detection": pend_prf,
                "incomplete_event_log_classification": inc_prf,
                "rework_identification": rework_prf,
                "valid_parallel_conformant_rate": round(parallel_conformant / max(1, len(gt["parallel_valid"])), 4),
                "valid_optional_omitted_conformant_rate": round(optional_conformant / max(1, len(gt["optional_omitted_valid"])), 4),
                "historical_v1_version_match_rate": round(v1_correct / max(1, len(gt["historical_v1_files"])), 4),
                "duration_calculation_mae_days": duration_mae,
            },
            "discovered_intelligence": {
                "unique_process_variants": pipe_res["process_graph"]["unique_variants_count"],
                "stage_bottlenecks_detected": len(pipe_res["bottlenecks"]["stage_bottlenecks"]),
                "top_stage_bottlenecks": pipe_res["bottlenecks"]["stage_bottlenecks"][:4],
                "office_bottlenecks_detected": len(pipe_res["bottlenecks"]["office_bottlenecks"]),
                "fifo_queues_analyzed": pipe_res["fifo_analysis"]["queues_analyzed"],
                "fifo_potential_deviations": pipe_res["fifo_analysis"]["potential_fifo_deviations"],
                "zero_duration_digital_steps_handled": len(gt["zero_duration_stage_files"]),
                "recommendations_generated": len(pipe_res["recommendations"]),
            },
        }

        (EVAL_DIR / "workflow_benchmark_summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return summary
    finally:
        db.close()


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, ensure_ascii=False))
