"""Deterministic Module B Engine: Data-Driven Transparency Diagnostic, Aggregation, History & Weighted Risk Index."""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.ai.prompts import CORE_SYSTEM_INSTRUCTION
from app.models import (
    ConsentRecord,
    Grievance,
    RtiRequest,
    TransparencyCalculationRun,
    TransparencyIndicator,
    TransparencyRecommendation,
    TransparencyScore,
)
from app.security import sanitize_ai_output
from app.services.indicator_normalization import (
    DEFAULT_NORMALIZATION_PROFILE,
    DEFAULT_RISK_THRESHOLDS,
    DEFAULT_WEIGHTS,
    get_active_scoring_config,
    normalize_indicator_value,
    validate_thresholds,
    validate_weights,
)

INDICATOR_FIELDS: Dict[str, str] = {
    "breach_rate": "breach_rate_score",
    "complaint_density": "complaint_density_score",
    "rti_pattern": "rti_pattern_score",
    "digitization_gap": "digitization_gap_score",
    "processing_variance": "processing_variance_score",
}

MINIMUM_RECOMMENDED_SAMPLE_SIZE = 200
SMALL_SAMPLE_SUPPRESSION_THRESHOLD = 5


def classify_risk_band(score: float, thresholds: Optional[Dict[str, float]] = None) -> str:
    """Classify 0–100 score into review-priority bands (never an accusation of corruption)."""
    th = thresholds or DEFAULT_RISK_THRESHOLDS
    if score < th["low_max"]:
        return "Low risk"
    if score < th["moderate_max"]:
        return "Moderate risk"
    if score < th["elevated_max"]:
        return "Elevated risk"
    if score < th["high_max"]:
        return "High risk"
    return "Critical review priority"


def _compute_row_score(
    row_dict: Dict[str, Any],
    weights: Dict[str, float],
    thresholds: Dict[str, float],
    *,
    min_coverage_pct: float = 55.0,
    min_sample_size: int = 30,
) -> Dict[str, Any]:
    """Compute weighted score cleanly, handling missing indicators via weight re-normalization (never 0)."""
    present_weight_sum = 0.0
    missing_indicators: List[str] = []
    raw_indicators: Dict[str, Optional[float]] = {}

    for key, col in INDICATOR_FIELDS.items():
        val = row_dict.get(col)
        if val is None:
            missing_indicators.append(key)
            raw_indicators[key] = None
        else:
            clamped = max(0.0, min(100.0, float(val)))
            raw_indicators[key] = round(clamped, 2)
            present_weight_sum += weights[key]

    sample_size = int(row_dict.get("sample_size") or 0)
    if present_weight_sum <= 0:
        return {
            "score": None,
            "risk_classification": "Insufficient data",
            "raw_indicators": raw_indicators,
            "contributions": {k: None for k in INDICATOR_FIELDS},
            "missing_indicators": missing_indicators,
            "data_coverage_pct": 0.0,
            "confidence_level": "Unavailable",
            "is_provisional": True,
        }

    contributions: Dict[str, Optional[float]] = {}
    weighted_sum = 0.0
    for key in INDICATOR_FIELDS:
        val = raw_indicators[key]
        if val is None:
            contributions[key] = None
        else:
            effective_weight = weights[key] / present_weight_sum
            contrib = round(val * effective_weight, 2)
            contributions[key] = contrib
            weighted_sum += val * effective_weight

    overall = round(weighted_sum, 2)
    coverage_pct = round(present_weight_sum * 100.0, 1)
    is_provisional = coverage_pct < min_coverage_pct or sample_size < min_sample_size

    if coverage_pct < 70.0 or sample_size < max(min_sample_size, 50):
        confidence = "Low"
    elif coverage_pct < 100.0 or sample_size < MINIMUM_RECOMMENDED_SAMPLE_SIZE:
        confidence = "Medium"
    else:
        confidence = "High"

    return {
        "score": overall,
        "risk_classification": classify_risk_band(overall, thresholds),
        "raw_indicators": raw_indicators,
        "contributions": contributions,
        "missing_indicators": missing_indicators,
        "data_coverage_pct": coverage_pct,
        "confidence_level": confidence,
        "is_provisional": is_provisional,
    }


def _pool_group_indicators(
    items: List[TransparencyIndicator],
    norm_profile: Dict[str, Dict[str, Any]],
    config_version: str,
) -> Dict[str, Any]:
    """
    Aggregate group metrics by pooling underlying numerators & denominators before recalculating
    ratios and normalizing — avoiding unweighted averaging of percentages across disparate sample sizes.
    """
    agg: Dict[str, Any] = {
        "sample_size": sum(int(i.sample_size or 0) for i in items),
        "raw_values": {},
        "indicator_statuses": {},
    }

    # 1. Breach Rate: sum(numerators) / sum(denominators) * 100
    b_pairs = [(i.breach_numerator, i.breach_denominator) for i in items if i.breach_numerator is not None and (i.breach_denominator or 0) > 0]
    if b_pairs:
        b_num = sum(p[0] for p in b_pairs)
        b_den = sum(p[1] for p in b_pairs)
        b_raw = round((b_num / b_den) * 100.0, 2)
        agg["breach_rate_score"] = normalize_indicator_value("breach_rate", b_raw, normalization_profile=norm_profile, config_version=config_version)["normalized_score"]
        agg["raw_values"]["breach_rate"] = {"raw_value": b_raw, "unit": "%", "numerator": b_num, "denominator": b_den}
        agg["indicator_statuses"]["breach_rate"] = "AVAILABLE"
    else:
        # Fallback for legacy imported stats rows lacking numerator/denominator: sample-size weighted mean
        w_vals = [(float(i.breach_rate_score), max(1, int(i.sample_size or 1))) for i in items if i.breach_rate_score is not None]
        if w_vals:
            agg["breach_rate_score"] = round(sum(v * w for v, w in w_vals) / sum(w for _, w in w_vals), 2)
            agg["raw_values"]["breach_rate"] = {"raw_value": agg["breach_rate_score"], "unit": "score_weighted", "numerator": None, "denominator": sum(w for _, w in w_vals)}
            agg["indicator_statuses"]["breach_rate"] = "AVAILABLE"
        else:
            agg["breach_rate_score"] = None
            agg["raw_values"]["breach_rate"] = None
            agg["indicator_statuses"]["breach_rate"] = "MISSING_SOURCE"

    # 2. Complaint Density: sum(eligible_complaints) / sum(eligible_txns) * 1000
    c_pairs = [(i.complaint_numerator, i.complaint_denominator) for i in items if i.complaint_numerator is not None and (i.complaint_denominator or 0) > 0]
    if c_pairs:
        c_num = sum(p[0] for p in c_pairs)
        c_den = sum(p[1] for p in c_pairs)
        c_raw = round((c_num / c_den) * 1000.0, 2)
        agg["complaint_density_score"] = normalize_indicator_value("complaint_density", c_raw, normalization_profile=norm_profile, config_version=config_version)["normalized_score"]
        agg["raw_values"]["complaint_density"] = {"raw_value": c_raw, "unit": "/1000 txns", "numerator": c_num, "denominator": c_den}
        agg["indicator_statuses"]["complaint_density"] = "AVAILABLE"
    else:
        w_vals = [(float(i.complaint_density_score), max(1, int(i.sample_size or 1))) for i in items if i.complaint_density_score is not None]
        if w_vals:
            agg["complaint_density_score"] = round(sum(v * w for v, w in w_vals) / sum(w for _, w in w_vals), 2)
            agg["raw_values"]["complaint_density"] = {"raw_value": agg["complaint_density_score"], "unit": "score_weighted", "numerator": None, "denominator": sum(w for _, w in w_vals)}
            agg["indicator_statuses"]["complaint_density"] = "AVAILABLE"
        else:
            agg["complaint_density_score"] = None
            agg["raw_values"]["complaint_density"] = None
            agg["indicator_statuses"]["complaint_density"] = "MISSING_SOURCE"

    # 3. RTI Transparency Share: sum(transparency_rtis) / sum(eligible_rtis) * 100
    r_pairs = [(i.rti_numerator, i.rti_denominator) for i in items if i.rti_numerator is not None and (i.rti_denominator or 0) > 0]
    if r_pairs:
        r_num = sum(p[0] for p in r_pairs)
        r_den = sum(p[1] for p in r_pairs)
        r_raw = round((r_num / r_den) * 100.0, 2)
        agg["rti_pattern_score"] = normalize_indicator_value("rti_pattern", r_raw, normalization_profile=norm_profile, config_version=config_version)["normalized_score"]
        agg["raw_values"]["rti_pattern"] = {"raw_value": r_raw, "unit": "%", "numerator": r_num, "denominator": r_den}
        agg["indicator_statuses"]["rti_pattern"] = "AVAILABLE"
    else:
        w_vals = [(float(i.rti_pattern_score), max(1, int(i.sample_size or 1))) for i in items if i.rti_pattern_score is not None]
        if w_vals:
            agg["rti_pattern_score"] = round(sum(v * w for v, w in w_vals) / sum(w for _, w in w_vals), 2)
            agg["raw_values"]["rti_pattern"] = {"raw_value": agg["rti_pattern_score"], "unit": "score_weighted", "numerator": None, "denominator": sum(w for _, w in w_vals)}
            agg["indicator_statuses"]["rti_pattern"] = "AVAILABLE"
        else:
            agg["rti_pattern_score"] = None
            agg["raw_values"]["rti_pattern"] = None
            agg["indicator_statuses"]["rti_pattern"] = "MISSING_SOURCE"

    # 4. Digitization Gap: pooled manual_weighted / total_applicable_stages * 100
    d_pairs = [(i.digitization_manual_count, i.digitization_total_stages) for i in items if i.digitization_manual_count is not None and (i.digitization_total_stages or 0) > 0]
    if d_pairs:
        d_num = sum(float(p[0]) for p in d_pairs)
        d_den = sum(int(p[1]) for p in d_pairs)
        d_raw = round((d_num / d_den) * 100.0, 2)
        agg["digitization_gap_score"] = normalize_indicator_value("digitization_gap", d_raw, normalization_profile=norm_profile, config_version=config_version)["normalized_score"]
        agg["raw_values"]["digitization_gap"] = {"raw_value": d_raw, "unit": "% manual", "numerator": round(d_num, 2), "denominator": d_den}
        agg["indicator_statuses"]["digitization_gap"] = "AVAILABLE"
    else:
        w_vals = [(float(i.digitization_gap_score), max(1, int(i.sample_size or 1))) for i in items if i.digitization_gap_score is not None]
        if w_vals:
            agg["digitization_gap_score"] = round(sum(v * w for v, w in w_vals) / sum(w for _, w in w_vals), 2)
            agg["raw_values"]["digitization_gap"] = {"raw_value": agg["digitization_gap_score"], "unit": "score_weighted", "numerator": None, "denominator": sum(w for _, w in w_vals)}
            agg["indicator_statuses"]["digitization_gap"] = "AVAILABLE"
        else:
            agg["digitization_gap_score"] = None
            agg["raw_values"]["digitization_gap"] = None
            agg["indicator_statuses"]["digitization_gap"] = "MISSING_SOURCE"

    # 5. Processing-Time Variance: Exact pooled within+between group variance across observations when stats exist
    v_items = [
        i for i in items
        if (i.variance_sample_size or 0) >= 2 and i.variance_mean_days is not None and i.variance_std_days is not None
    ]
    if v_items:
        total_n = sum(int(i.variance_sample_size) for i in v_items)
        pooled_mean = sum(float(i.variance_mean_days) * int(i.variance_sample_size) for i in v_items) / total_n
        ss_within = sum((int(i.variance_sample_size) - 1) * (float(i.variance_std_days) ** 2) for i in v_items)
        ss_between = sum(int(i.variance_sample_size) * ((float(i.variance_mean_days) - pooled_mean) ** 2) for i in v_items)
        pooled_std = math.sqrt((ss_within + ss_between) / max(1, total_n - 1))
        pooled_cv = 0.0 if pooled_mean <= 0 else round((pooled_std / pooled_mean) * 100.0, 2)
        agg["processing_variance_score"] = normalize_indicator_value("processing_variance", pooled_cv, normalization_profile=norm_profile, config_version=config_version)["normalized_score"]
        agg["raw_values"]["processing_variance"] = {"raw_value": pooled_cv, "unit": "CV_%", "mean_days": round(pooled_mean, 2), "std_days": round(pooled_std, 2), "denominator": total_n}
        agg["indicator_statuses"]["processing_variance"] = "AVAILABLE"
    else:
        w_vals = [(float(i.processing_variance_score), max(1, int(i.sample_size or 1))) for i in items if i.processing_variance_score is not None]
        if w_vals:
            agg["processing_variance_score"] = round(sum(v * w for v, w in w_vals) / sum(w for _, w in w_vals), 2)
            agg["raw_values"]["processing_variance"] = {"raw_value": agg["processing_variance_score"], "unit": "score_weighted", "denominator": sum(w for _, w in w_vals)}
            agg["indicator_statuses"]["processing_variance"] = "AVAILABLE"
        else:
            agg["processing_variance_score"] = None
            agg["raw_values"]["processing_variance"] = None
            agg["indicator_statuses"]["processing_variance"] = "MISSING_SOURCE"

    return agg


def _aggregate_group(
    rows: List[TransparencyIndicator],
    group_field: str,
    weights: Dict[str, float],
    thresholds: Dict[str, float],
    norm_profile: Dict[str, Dict[str, Any]],
    config_version: str,
    min_coverage_pct: float,
    min_sample_size: int,
) -> List[Dict[str, Any]]:
    buckets: Dict[str, List[TransparencyIndicator]] = defaultdict(list)
    for r in rows:
        buckets[getattr(r, group_field)].append(r)

    result = []
    for name, items in buckets.items():
        agg = _pool_group_indicators(items, norm_profile, config_version)
        computed = _compute_row_score(
            agg,
            weights,
            thresholds,
            min_coverage_pct=min_coverage_pct,
            min_sample_size=min_sample_size,
        )
        result.append({
            "name": name,
            "record_count": len(items),
            "sample_size": agg["sample_size"],
            "raw_values": agg["raw_values"],
            "indicator_statuses": agg["indicator_statuses"],
            "aggregation_method": "pooled_numerator_denominator_and_pooled_variance",
            **computed,
        })
    # Sort strictly: complete/sufficient-sample entities rank before provisional, then descending score, deterministic tie-breaker by name
    result.sort(
        key=lambda x: (
            not x["is_provisional"],
            x["score"] if x["score"] is not None else -1.0,
            x["sample_size"],
        ),
        reverse=True,
    )
    return result


def _row_raw_payload(r: TransparencyIndicator) -> Dict[str, Any]:
    return {
        "raw_values": {
            "breach_rate": {"raw_value": r.breach_raw_rate, "unit": "%", "numerator": r.breach_numerator, "denominator": r.breach_denominator, "excluded": r.breach_excluded_count, "status": r.breach_status},
            "complaint_density": {"raw_value": r.complaint_raw_density, "unit": "/1000 txns", "numerator": r.complaint_numerator, "denominator": r.complaint_denominator, "status": r.complaint_status},
            "rti_pattern": {"raw_value": r.rti_raw_share, "unit": "%", "numerator": r.rti_numerator, "denominator": r.rti_denominator, "status": r.rti_status},
            "digitization_gap": {"raw_value": r.digitization_raw_gap, "unit": "% manual", "manual_weighted": r.digitization_manual_count, "partial_count": r.digitization_partial_count, "total_stages": r.digitization_total_stages, "status": r.digitization_status},
            "processing_variance": {"raw_value": r.variance_raw_cv, "unit": "CV_%", "mean_days": r.variance_mean_days, "std_days": r.variance_std_days, "iqr_days": r.variance_iqr_days, "outliers": r.variance_outlier_count, "sample_size": r.variance_sample_size, "status": r.variance_status},
        },
        "indicator_statuses": {
            "breach_rate": r.breach_status or ("AVAILABLE" if r.breach_rate_score is not None else "MISSING_SOURCE"),
            "complaint_density": r.complaint_status or ("AVAILABLE" if r.complaint_density_score is not None else "MISSING_SOURCE"),
            "rti_pattern": r.rti_status or ("AVAILABLE" if r.rti_pattern_score is not None else "MISSING_SOURCE"),
            "digitization_gap": r.digitization_status or ("AVAILABLE" if r.digitization_gap_score is not None else "MISSING_SOURCE"),
            "processing_variance": r.variance_status or ("AVAILABLE" if r.processing_variance_score is not None else "MISSING_SOURCE"),
        },
    }


def compute_transparency_index_report(
    db: Session,
    weights: Optional[Dict[str, float]] = None,
    thresholds: Optional[Dict[str, float]] = None,
    period: str = "2026-Q4",
    source_classification: Optional[str] = None,
    department: Optional[str] = None,
    district: Optional[str] = None,
    office: Optional[str] = None,
    service: Optional[str] = None,
    min_sample_override: Optional[int] = None,
    persist_snapshot: bool = False,
) -> Dict[str, Any]:
    """Module B: Compute configurable weighted Transparency-Risk Index without silent period fallbacks or synthetic mixing."""
    cfg = get_active_scoring_config(db)
    w = validate_weights(weights or cfg["weights"])
    th = validate_thresholds(thresholds or cfg["risk_thresholds"])
    norm_profile = cfg["normalization_profile"]
    min_cov = float(cfg["min_evidence_coverage_pct"])
    min_samp = int(min_sample_override if min_sample_override is not None else cfg["min_sample_size"])
    cfg_ver = cfg["config_version"]

    base_q = db.query(TransparencyIndicator)
    if source_classification:
        base_q = base_q.filter(TransparencyIndicator.source_classification == source_classification)
    else:
        # Never mix SYNTHETIC_DEMONSTRATION with live verified sources silently: inspect what scope is active
        has_verified = db.query(TransparencyIndicator).filter(TransparencyIndicator.source_classification == "VERIFIED_PUBLIC_GOVERNMENT").count() > 0
        default_src = "VERIFIED_PUBLIC_GOVERNMENT" if has_verified else "SYNTHETIC_DEMONSTRATION"
        source_classification = default_src
        base_q = base_q.filter(TransparencyIndicator.source_classification == default_src)

    all_scope_rows = base_q.all()
    available_periods = sorted({r.period_label for r in all_scope_rows})

    # CRITICAL FIX: Strict period filtering — NEVER fall back to `all_rows` when period has 0 rows!
    current_rows = [r for r in all_scope_rows if r.period_label == period]
    if department:
        current_rows = [r for r in current_rows if department.lower() in r.department.lower()]
    if district:
        current_rows = [r for r in current_rows if district.lower() in r.district.lower()]
    if office:
        current_rows = [r for r in current_rows if office.lower() in r.office_name.lower()]
    if service:
        current_rows = [r for r in current_rows if service.lower() in r.service_name.lower()]

    data_source_label = (
        "synthetic_demonstration"
        if source_classification == "SYNTHETIC_DEMONSTRATION"
        else source_classification.lower()
    )

    if not current_rows:
        return {
            "no_data": True,
            "message": f"No data available for the selected reporting period ({period}).",
            "data_source_label": data_source_label,
            "source_classification": source_classification,
            "period": period,
            "available_periods": available_periods,
            "config_version": cfg_ver,
            "methodology": {
                "description": "Proposed MCA Project Composite Index (not an official government standard). Higher scores indicate administrative review priority, NOT proof of corruption.",
                "weights": w,
                "thresholds": th,
                "normalization": norm_profile,
                "denominators": "Breach rate (% eligible apps), Complaint density (/1k eligible txns), RTI patterns (% status/delay RTIs), Digitization gap (% manual/weighted stages), Processing variance (CV %).",
                "minimum_sample_requirement": f"{min_samp} applications (min) / {MINIMUM_RECOMMENDED_SAMPLE_SIZE} recommended for High confidence; >= {min_cov}% evidence coverage.",
                "missing_data_handling": "Missing indicators are never treated as zero risk. Weights re-normalize across available metrics and low-coverage/low-sample scores are flagged Provisional.",
            },
            "overall": {
                "scope": "Overall Aggregate",
                "sample_size": 0,
                "score": None,
                "risk_classification": "Insufficient data",
                "raw_indicators": {k: None for k in INDICATOR_FIELDS},
                "contributions": {k: None for k in INDICATOR_FIELDS},
                "missing_indicators": list(INDICATOR_FIELDS.keys()),
                "data_coverage_pct": 0.0,
                "confidence_level": "Unavailable",
                "is_provisional": True,
            },
            "by_department": [],
            "by_district": [],
            "by_service": [],
            "by_office": [],
            "provisional_offices": [],
            "excluded_from_ranking_count": 0,
            "historical_trends": [],
        }

    office_scores = []
    provisional_offices = []
    for r in current_rows:
        row_dict = {
            "breach_rate_score": r.breach_rate_score,
            "complaint_density_score": r.complaint_density_score,
            "rti_pattern_score": r.rti_pattern_score,
            "digitization_gap_score": r.digitization_gap_score,
            "processing_variance_score": r.processing_variance_score,
            "sample_size": r.sample_size,
        }
        calc = _compute_row_score(row_dict, w, th, min_coverage_pct=min_cov, min_sample_size=min_samp)
        raw_extra = _row_raw_payload(r)
        try:
            ds_ids = json.loads(r.source_dataset_ids_json or "[]")
        except Exception:
            ds_ids = []
        item = {
            "indicator_id": r.indicator_id,
            "office_name": r.office_name,
            "office_code": r.office_code,
            "department": r.department,
            "district": r.district,
            "service_name": r.service_name,
            "service_code": r.service_code,
            "period_label": r.period_label,
            "sample_size": r.sample_size,
            "is_demo_data": bool(r.is_demo_data),
            "source_classification": r.source_classification,
            "source_dataset_ids": ds_ids,
            "config_version": r.config_version or cfg_ver,
            "calculated_at": r.calculated_at.isoformat() if r.calculated_at else None,
            **raw_extra,
            **calc,
        }
        office_scores.append(item)
        if item["is_provisional"]:
            provisional_offices.append(item)

    # Sort complete rankings strictly before provisional rankings, then descending score, then sample size
    office_scores.sort(
        key=lambda x: (
            not x["is_provisional"],
            x["score"] if x["score"] is not None else -1.0,
            x["sample_size"],
            x["office_name"],
        ),
        reverse=True,
    )
    for idx, row in enumerate(office_scores, start=1):
        row["rank"] = idx

    # Overall aggregate using pooled numerators/denominators & pooled variance
    overall_agg = _pool_group_indicators(current_rows, norm_profile, cfg_ver)
    overall_calc = _compute_row_score(overall_agg, w, th, min_coverage_pct=min_cov, min_sample_size=min_samp)

    # Historical trends computed strictly per period inside the same source_classification
    historical_trends = []
    for p_label in available_periods:
        p_rows = [r for r in all_scope_rows if r.period_label == p_label]
        p_agg = _pool_group_indicators(p_rows, norm_profile, cfg_ver)
        p_calc = _compute_row_score(p_agg, w, th, min_coverage_pct=min_cov, min_sample_size=min_samp)
        historical_trends.append({
            "period": p_label,
            "overall_score": p_calc["score"],
            "risk_classification": p_calc["risk_classification"],
            "data_coverage_pct": p_calc["data_coverage_pct"],
            "confidence_level": p_calc["confidence_level"],
            "sample_size": p_agg["sample_size"],
            "record_count": len(p_rows),
            "config_version": cfg_ver,
        })

    if persist_snapshot and overall_calc["score"] is not None:
        all_ds = sorted({did for o in office_scores for did in o.get("source_dataset_ids", [])})
        db.add(
            TransparencyScore(
                scope_type="overall",
                scope_name="Karnataka Aggregate",
                period_label=period,
                overall_score=overall_calc["score"],
                risk_classification=overall_calc["risk_classification"],
                weights_json=json.dumps(w),
                indicator_contributions_json=json.dumps(overall_calc["contributions"]),
                indicator_details_json=json.dumps(overall_agg["raw_values"]),
                missing_indicators_json=json.dumps(overall_calc["missing_indicators"]),
                evidence_coverage_pct=overall_calc["data_coverage_pct"],
                sample_size=overall_agg["sample_size"],
                confidence_level=overall_calc["confidence_level"],
                is_provisional=overall_calc["is_provisional"],
                config_version=cfg_ver,
                source_classification=source_classification,
                source_dataset_ids_json=json.dumps(all_ds),
                is_demo_data=(source_classification == "SYNTHETIC_DEMONSTRATION"),
            )
        )
        db.commit()

    latest_run = (
        db.query(TransparencyCalculationRun)
        .filter(
            TransparencyCalculationRun.period_label == period,
            TransparencyCalculationRun.source_classification == source_classification,
            TransparencyCalculationRun.status == "COMPLETED",
        )
        .order_by(TransparencyCalculationRun.run_id.desc())
        .first()
    )

    return {
        "no_data": False,
        "data_source_label": data_source_label,
        "source_classification": source_classification,
        "period": period,
        "available_periods": available_periods,
        "config_version": cfg_ver,
        "calculation_timestamp": latest_run.completed_at.isoformat() if latest_run and latest_run.completed_at else None,
        "methodology": {
            "description": "Proposed MCA Project Composite Index (not an official government standard). Higher scores indicate administrative review priority, NOT proven corruption.",
            "weights": w,
            "thresholds": th,
            "normalization": norm_profile,
            "denominators": "Complaint density normalized per 1,000 eligible service transactions; breach rate as % of eligible Sakala/statutory transactions; RTI pattern as % file-status/delay/reason inquiries; digitization gap as weighted % manual stages; processing variance via CV (StdDev/Mean * 100).",
            "minimum_sample_requirement": f"{min_samp} applications (min) / {MINIMUM_RECOMMENDED_SAMPLE_SIZE} for High confidence; >= {min_cov}% evidence coverage.",
            "missing_data_handling": "Missing indicators are never converted to zero risk. Effective weights re-normalize across available indicators, missing indicator names are listed explicitly, and incomplete/low-sample records are flagged Provisional.",
        },
        "overall": {
            "scope": "Overall Aggregate",
            "sample_size": overall_agg["sample_size"],
            "raw_values": overall_agg["raw_values"],
            "indicator_statuses": overall_agg["indicator_statuses"],
            **overall_calc,
        },
        "by_department": _aggregate_group(current_rows, "department", w, th, norm_profile, cfg_ver, min_cov, min_samp),
        "by_district": _aggregate_group(current_rows, "district", w, th, norm_profile, cfg_ver, min_cov, min_samp),
        "by_service": _aggregate_group(current_rows, "service_name", w, th, norm_profile, cfg_ver, min_cov, min_samp),
        "by_office": office_scores,
        "provisional_offices": provisional_offices,
        "excluded_from_ranking_count": sum(1 for o in office_scores if o["score"] is None),
        "historical_trends": historical_trends,
    }


def get_historical_comparison(
    db: Session,
    *,
    period: str = "2026-Q4",
    previous_period: str = "2026-Q3",
    source_classification: Optional[str] = None,
) -> Dict[str, Any]:
    """Compare current and previous reporting periods while flagging config-version compatibility."""
    curr = compute_transparency_index_report(db, period=period, source_classification=source_classification)
    prev = compute_transparency_index_report(db, period=previous_period, source_classification=curr["source_classification"])

    if curr.get("no_data") or prev.get("no_data"):
        return {
            "comparable": False,
            "period": period,
            "previous_period": previous_period,
            "source_classification": curr["source_classification"],
            "message": "Historical comparison unavailable because one or both selected periods contain no eligible records.",
            "current_overall": curr.get("overall"),
            "previous_overall": prev.get("overall"),
            "office_comparisons": [],
        }

    curr_score = curr["overall"]["score"]
    prev_score = prev["overall"]["score"]
    score_delta = round(curr_score - prev_score, 2) if (curr_score is not None and prev_score is not None) else None
    cov_delta = round(curr["overall"]["data_coverage_pct"] - prev["overall"]["data_coverage_pct"], 1)

    indicator_deltas: Dict[str, Optional[float]] = {}
    for k in INDICATOR_FIELDS:
        c_val = curr["overall"]["raw_indicators"].get(k)
        p_val = prev["overall"]["raw_indicators"].get(k)
        indicator_deltas[k] = round(c_val - p_val, 2) if (c_val is not None and p_val is not None) else None

    prev_map = {(o["office_name"], o["service_name"]): o for o in prev["by_office"]}
    office_comps = []
    for o in curr["by_office"]:
        po = prev_map.get((o["office_name"], o["service_name"]))
        if not po or o["score"] is None or po["score"] is None:
            continue
        office_comps.append({
            "office_name": o["office_name"],
            "service_name": o["service_name"],
            "current_score": o["score"],
            "previous_score": po["score"],
            "score_delta": round(o["score"] - po["score"], 2),
            "current_band": o["risk_classification"],
            "previous_band": po["risk_classification"],
            "band_changed": o["risk_classification"] != po["risk_classification"],
            "coverage_delta": round(o["data_coverage_pct"] - po["data_coverage_pct"], 1),
            "methodology_compatible": o["config_version"] == po["config_version"],
        })

    return {
        "comparable": True,
        "period": period,
        "previous_period": previous_period,
        "source_classification": curr["source_classification"],
        "methodology_compatible": curr["config_version"] == prev["config_version"],
        "config_version": curr["config_version"],
        "score_delta": score_delta,
        "coverage_delta": cov_delta,
        "classification_changed": curr["overall"]["risk_classification"] != prev["overall"]["risk_classification"],
        "indicator_deltas": indicator_deltas,
        "current_overall": curr["overall"],
        "previous_overall": prev["overall"],
        "office_comparisons": sorted(office_comps, key=lambda x: abs(x["score_delta"]), reverse=True),
    }


def build_transparency_diagnostics(
    db: Session,
    department: Optional[str] = None,
    district: Optional[str] = None,
    office: Optional[str] = None,
    service: Optional[str] = None,
    issue_category: Optional[str] = None,
    period: str = "2026-Q4",
    source_classification: Optional[str] = None,
    use_ai_summary: bool = True,
) -> Dict[str, Any]:
    """Module B Diagnostic & Upgrade Support: identifies contributing drivers, data quality gaps & recommendations (distinct from Index ranking)."""
    cfg = get_active_scoring_config(db)
    weights = cfg["weights"]
    norm_profile = cfg["normalization_profile"]
    thresholds = cfg["risk_thresholds"]

    if not source_classification:
        has_ver = db.query(TransparencyIndicator).filter(TransparencyIndicator.source_classification == "VERIFIED_PUBLIC_GOVERNMENT").count() > 0
        source_classification = "VERIFIED_PUBLIC_GOVERNMENT" if has_ver else "SYNTHETIC_DEMONSTRATION"

    rows = (
        db.query(TransparencyIndicator)
        .filter(
            TransparencyIndicator.period_label == period,
            TransparencyIndicator.source_classification == source_classification,
        )
        .all()
    )
    filtered = []
    for r in rows:
        if department and department.lower() not in r.department.lower():
            continue
        if district and district.lower() not in r.district.lower():
            continue
        if office and office.lower() not in r.office_name.lower():
            continue
        if service and service.lower() not in r.service_name.lower():
            continue
        filtered.append(r)

    # Privacy-aware grievance & RTI summary with DPDP consent filter + small-sample suppression
    active_consent_ids = {
        c.consent_id
        for c in db.query(ConsentRecord)
        .filter(
            ConsentRecord.granted.is_(True),
            ConsentRecord.purpose.in_(["MODULE_B_ANONYMIZED_ANALYTICS", "ALL_GOVERNANCE_ANALYTICS"]),
        )
        .all()
    }
    raw_grvs = db.query(Grievance).filter(Grievance.source_classification == source_classification).all()
    if source_classification == "CONSENTED_CITIZEN_DATA":
        grievances = [g for g in raw_grvs if g.is_anonymized_consented and g.consent_id in active_consent_ids and (g.status or "").lower() != "draft"]
    else:
        grievances = raw_grvs

    rti_count = db.query(RtiRequest).filter(RtiRequest.source_classification == source_classification).count()

    if len(grievances) < SMALL_SAMPLE_SUPPRESSION_THRESHOLD:
        by_service_agg: List[Dict[str, Any]] = []
        by_cat_agg: List[Dict[str, Any]] = []
    else:
        service_grievances = Counter(g.service.service_name.split(" (")[0] if g.service else "General" for g in grievances)
        category_grievances = Counter(g.complaint_category or g.status for g in grievances)
        by_service_agg = [{"name": k, "count": v} for k, v in service_grievances.most_common() if v >= 3]
        by_cat_agg = [{"name": k, "count": v} for k, v in category_grievances.most_common() if v >= 3]

    findings: List[Dict[str, Any]] = []
    dominant_driver_counts: Counter = Counter()

    for r in filtered:
        calc = _compute_row_score(
            {
                "breach_rate_score": r.breach_rate_score,
                "complaint_density_score": r.complaint_density_score,
                "rti_pattern_score": r.rti_pattern_score,
                "digitization_gap_score": r.digitization_gap_score,
                "processing_variance_score": r.processing_variance_score,
                "sample_size": r.sample_size,
            },
            weights,
            thresholds,
            min_coverage_pct=cfg["min_evidence_coverage_pct"],
            min_sample_size=cfg["min_sample_size"],
        )
        valid_contribs = {k: v for k, v in calc["contributions"].items() if v is not None}
        dominant_key = max(valid_contribs, key=lambda k: valid_contribs[k]) if valid_contribs else None
        if dominant_key:
            dominant_driver_counts[dominant_key] += 1

        # 1. SLA Breach / Service Delay
        if r.breach_rate_score is not None and r.breach_rate_score >= 40.0:
            cat = "Service Delays & SLA Breaches"
            if not issue_category or issue_category.lower() in cat.lower():
                ev_detail = (
                    f"{r.breach_raw_rate}% breach rate ({r.breach_numerator}/{r.breach_denominator} eligible apps, normalized {r.breach_rate_score}/100)"
                    if r.breach_raw_rate is not None
                    else f"Normalized breach-rate indicator is {r.breach_rate_score}/100 across {r.sample_size} records."
                )
                findings.append({
                    "identified_issue": f"Elevated statutory deadline breach rate in {r.service_name}",
                    "category": cat,
                    "dominant_factor": dominant_key == "breach_rate",
                    "supporting_evidence": ev_detail,
                    "affected_department_or_service": f"{r.department} — {r.service_name} ({r.office_name}, {r.district})",
                    "record_count": r.sample_size,
                    "observed_pattern": f"Repeated applications exceeded verified timelines during {r.period_label} (excluded {r.breach_excluded_count or 0} unverified/invalid/duplicate rows).",
                    "possible_contributing_factors": "Possible verification queue congestion, intermittent staffing, or surge in filings (statistical hypothesis requiring office verification; not evidence of wrongdoing).",
                    "severity": "High" if r.breach_rate_score >= 60 else "Moderate",
                    "data_limitations": f"Scope: {source_classification}; cost/ROI data not modeled.",
                    "recommended_corrective_action": "Review recurring administrative bottlenecks and inspect verification stage dwell times.",
                })

        # 2. Complaint Density
        if r.complaint_density_score is not None and r.complaint_density_score >= 45.0:
            cat = "Complaint Intensity"
            if not issue_category or issue_category.lower() in cat.lower():
                ev_cd = (
                    f"{r.complaint_raw_density} complaints per 1,000 transactions ({r.complaint_numerator}/{r.complaint_denominator}, score {r.complaint_density_score}/100)."
                    if r.complaint_raw_density is not None
                    else f"Complaint density normalized score {r.complaint_density_score}/100."
                )
                findings.append({
                    "identified_issue": f"Elevated citizen grievance density for {r.service_name}",
                    "category": cat,
                    "dominant_factor": dominant_key == "complaint_density",
                    "supporting_evidence": ev_cd,
                    "affected_department_or_service": f"{r.office_name} ({r.service_name})",
                    "record_count": r.sample_size,
                    "observed_pattern": "Higher volume of anonymized/consented complaints normalized by transaction denominator.",
                    "possible_contributing_factors": "Unclear status updates, documentary rejections, or delayed follow-up communication.",
                    "severity": "High" if r.complaint_density_score >= 65 else "Moderate",
                    "data_limitations": "Only consented/authorized grievance records counted.",
                    "recommended_corrective_action": "Improve citizen communication and standardize document verification checklists.",
                })

        # 3. RTI Information Demand
        if r.rti_pattern_score is not None and r.rti_pattern_score >= 50.0:
            cat = "RTI Information Demand"
            if not issue_category or issue_category.lower() in cat.lower():
                ev_rti = (
                    f"{r.rti_raw_share}% ({r.rti_numerator}/{r.rti_denominator}) RTI filings sought file status, delay reasons, or procedural records."
                    if r.rti_raw_share is not None
                    else f"RTI pattern normalized score {r.rti_pattern_score}/100."
                )
                findings.append({
                    "identified_issue": f"High status/delay RTI information demand at {r.office_name}",
                    "category": cat,
                    "dominant_factor": dominant_key == "rti_pattern",
                    "supporting_evidence": ev_rti,
                    "affected_department_or_service": f"{r.office_name} ({r.service_name})",
                    "record_count": r.rti_denominator or r.sample_size,
                    "observed_pattern": "Notable share of RTI requests relate to basic tracking/pendency visibility.",
                    "possible_contributing_factors": "Status portal gaps or missing proactive procedural disclosures (measures information-access demand, NOT administrative misconduct).",
                    "severity": "Moderate",
                    "data_limitations": "Rule-based RTI classification baseline (Phase 5).",
                    "recommended_corrective_action": "Improve proactive application-status visibility and publish relevant procedural checklists.",
                })

        # 4. Digitization Gaps
        if r.digitization_gap_score is not None and r.digitization_gap_score >= 35.0:
            cat = "Digitization Gaps"
            if not issue_category or issue_category.lower() in cat.lower():
                findings.append({
                    "identified_issue": f"Manual workflow steps & digitization gap at {r.office_name}",
                    "category": cat,
                    "dominant_factor": dominant_key == "digitization_gap",
                    "supporting_evidence": f"Digitization gap raw share {r.digitization_raw_gap or r.digitization_gap_score}% ({r.digitization_total_stages or 'N/A'} stages); processing variance CV={r.variance_raw_cv or 'N/A'}%.",
                    "affected_department_or_service": f"{r.office_name} ({r.service_name})",
                    "record_count": r.sample_size,
                    "observed_pattern": "Significant non-digital stage share documented in workflow definitions.",
                    "possible_contributing_factors": "Physical ledger steps or offline verification handoffs (correlation with variance is noted cautiously without assuming direct causation).",
                    "severity": "High" if r.digitization_gap_score >= 55 else "Moderate",
                    "data_limitations": "Live Seva Sindhu / eOffice integration is not present.",
                    "recommended_corrective_action": "Digitize applicable manual verification stages where feasible.",
                })

        # 5. Processing-Time Inconsistency
        if r.processing_variance_score is not None and r.processing_variance_score >= 45.0:
            cat = "Processing Inconsistency"
            if not issue_category or issue_category.lower() in cat.lower():
                findings.append({
                    "identified_issue": f"Wide processing-time dispersion in {r.service_name}",
                    "category": cat,
                    "dominant_factor": dominant_key == "processing_variance",
                    "supporting_evidence": f"CV={r.variance_raw_cv}% (Mean={r.variance_mean_days}d, StdDev={r.variance_std_days}d, IQR={r.variance_iqr_days}d, Outliers retained={r.variance_outlier_count}) across n={r.variance_sample_size}.",
                    "affected_department_or_service": f"{r.office_name} ({r.service_name})",
                    "record_count": r.variance_sample_size or r.sample_size,
                    "observed_pattern": "Substantial turnaround variation across completed applications (legitimate long-tail delays preserved).",
                    "possible_contributing_factors": "Inconsistent officer routing, missing-document loops, or FIFO queue bypasses.",
                    "severity": "High" if r.processing_variance_score >= 65 else "Moderate",
                    "data_limitations": "Stage-level transition anomalies will be decomposed further in Phase 7.",
                    "recommended_corrective_action": "Standardize service procedures and monitor turnaround outliers.",
                })

        # 6. Data Completeness & Sample Threshold Diagnostics
        missing_fields = [k for k, col in INDICATOR_FIELDS.items() if getattr(r, col) is None]
        if missing_fields or r.sample_size < cfg["min_sample_size"]:
            cat = "Data Completeness"
            if not issue_category or issue_category.lower() in cat.lower():
                findings.append({
                    "identified_issue": f"Incomplete evidence coverage at {r.office_name}",
                    "category": cat,
                    "dominant_factor": False,
                    "supporting_evidence": f"Missing: {', '.join(missing_fields) or 'None'}; sample size={r.sample_size} (min threshold={cfg['min_sample_size']}), coverage={r.evidence_coverage_pct}%.",
                    "affected_department_or_service": f"{r.department} — {r.office_name} ({r.service_name})",
                    "record_count": r.sample_size,
                    "observed_pattern": "Provisional evaluation only due to missing indicator feeds or small sample size.",
                    "possible_contributing_factors": "Missing denominator transactions, insufficient RTI filings, or unrecorded workflow digitization map.",
                    "severity": "Low",
                    "data_limitations": "Excluded from primary complete-coverage policy ranking until minimum evidence threshold is met.",
                    "recommended_corrective_action": "Acquire missing denominator/stage feeds cleanly via Admin Dataset Ingestion.",
                })

    total_cells = len(filtered) * len(INDICATOR_FIELDS)
    missing_cells = sum(1 for r in filtered for col in INDICATOR_FIELDS.values() if getattr(r, col) is None)
    completeness_pct = round(((total_cells - missing_cells) / total_cells) * 100.0, 1) if total_cells else 0.0

    rec_rows = (
        db.query(TransparencyRecommendation)
        .filter(
            TransparencyRecommendation.period_label == period,
            TransparencyRecommendation.source_classification == source_classification,
        )
        .order_by(TransparencyRecommendation.rec_id.desc())
        .limit(20)
        .all()
    )
    recommendations = [
        {
            "rec_id": rec.rec_id,
            "title": rec.title,
            "supporting_indicator": rec.supporting_indicator,
            "supporting_evidence": rec.supporting_evidence,
            "affected_service": rec.service_name,
            "affected_office": rec.office_name,
            "department": rec.department,
            "district": rec.district,
            "priority": rec.priority,
            "expected_objective": rec.expected_objective,
            "data_limitations": rec.data_limitations,
            "cost_comparison_note": rec.cost_comparison_note,
        }
        for rec in rec_rows
        if (not office or office.lower() in rec.office_name.lower())
        and (not service or service.lower() in rec.service_name.lower())
    ]

    ai_narrative = (
        f"Analyzed {len(filtered)} office-service indicator buckets for period {period} ({source_classification}, {completeness_pct}% cell completeness) "
        f"using pooled numerator/denominator methodology ({cfg['config_version']}). "
        f"Identified {len(findings)} diagnostic signals and {len(recommendations)} structured recommendations. "
        "All metrics express statistical review priority and process gaps — never proof of corruption."
    )
    if use_ai_summary and janadrishti_ai.has_api and findings:
        try:
            prompt = (
                "Summarize these governance diagnostic findings strictly from the JSON numbers below. "
                "Never invent statistics or accuse any named officials of corruption. Clearly distinguish observed patterns from possible contributing hypotheses.\n\n"
                f"{json.dumps(findings[:6], ensure_ascii=False)}"
            )
            res = janadrishti_ai.generate_text(prompt=prompt, system_instruction=CORE_SYSTEM_INSTRUCTION)
            if res.get("text"):
                ai_narrative = sanitize_ai_output(res["text"])
        except Exception:
            pass

    # Phase 6 ML Intelligence Integration (distinct from deterministic 5-indicator Index)
    from app.models import (
        AdministrativeAnomaly,
        ComplaintClassification,
        ComplaintCluster,
        MLModelRegistry,
        ReconstructedFileJourney,
        WorkflowRecommendation,
        WorkflowStageBaseline,
    )
    from app.ml.clustering import detect_emerging_patterns

    # Safe Aggregate-Only Module C Bridge (zero individual file/officer leakage; 5-indicator Index preserved intact)
    wf_base_q = db.query(WorkflowStageBaseline).filter(
        WorkflowStageBaseline.source_classification == source_classification,
        WorkflowStageBaseline.observation_type == "COMPLETED",
    )
    if service:
        wf_base_q = wf_base_q.filter(WorkflowStageBaseline.service_name.ilike(f"%{service}%"))
    wf_bases = wf_base_q.order_by(WorkflowStageBaseline.p90_days.desc()).limit(6).all()
    wf_j_total = (
        db.query(ReconstructedFileJourney)
        .filter(ReconstructedFileJourney.source_classification == source_classification)
        .count()
    )
    wf_rework_total = (
        db.query(ReconstructedFileJourney)
        .filter(
            ReconstructedFileJourney.source_classification == source_classification,
            ReconstructedFileJourney.rework_count > 0,
        )
        .count()
    )
    wf_recs = (
        db.query(WorkflowRecommendation)
        .filter(WorkflowRecommendation.source_classification == source_classification)
        .limit(4)
        .all()
    )
    workflow_aggregate_insights = {
        "available": wf_j_total > 0,
        "reconstructed_files_total": wf_j_total,
        "rework_share_pct": round((wf_rework_total / max(1, wf_j_total)) * 100.0, 2) if wf_j_total else 0.0,
        "top_stage_durations": [
            {
                "service_name": b.service_name,
                "stage_id": b.stage_id,
                "median_days": b.median_days,
                "p90_days": b.p90_days,
                "pending_count": b.pending_count,
                "sample_size": b.sample_size,
            }
            for b in wf_bases
        ],
        "process_improvement_signals": [
            {
                "service_name": r.service_name,
                "stage_id": r.stage_id,
                "finding_summary": r.finding_summary,
                "priority": r.priority,
            }
            for r in wf_recs
        ],
        "privacy_and_scope_note": "Aggregate stage statistics only; never modifies the 5-indicator Transparency Index and never leaks to Citizen views.",
    }

    ml_cls_rows = (
        db.query(ComplaintClassification)
        .filter(ComplaintClassification.source_classification == source_classification)
        .all()
    )
    ml_cat_counts = Counter(
        (c.human_corrected_category or c.predicted_category) for c in ml_cls_rows
    )
    ml_clusters = (
        db.query(ComplaintCluster)
        .filter(ComplaintCluster.source_classification == source_classification)
        .order_by(ComplaintCluster.member_count.desc())
        .limit(6)
        .all()
    )
    anom_q = db.query(AdministrativeAnomaly).filter(
        AdministrativeAnomaly.source_classification == source_classification
    )
    if office:
        anom_q = anom_q.filter(AdministrativeAnomaly.office_name.ilike(f"%{office}%"))
    if service:
        anom_q = anom_q.filter(AdministrativeAnomaly.service_name.ilike(f"%{service}%"))
    ml_anomalies = anom_q.order_by(AdministrativeAnomaly.anomaly_score.desc()).limit(8).all()
    active_clf_model = (
        db.query(MLModelRegistry)
        .filter(MLModelRegistry.model_purpose == "COMPLAINT_CLASSIFICATION", MLModelRegistry.is_active.is_(True))
        .first()
    )
    emerging_summary = detect_emerging_patterns(db, source_classification=source_classification)

    ml_insights = {
        "active_model_version": active_clf_model.model_version if active_clf_model else None,
        "active_algorithm": active_clf_model.algorithm if active_clf_model else None,
        "classified_complaints_count": len(ml_cls_rows),
        "dominant_ml_categories": [
            {"category": k, "count": v} for k, v in ml_cat_counts.most_common(6)
        ] if len(ml_cls_rows) >= SMALL_SAMPLE_SUPPRESSION_THRESHOLD else [],
        "semantic_clusters": [
            {
                "cluster_code": cl.cluster_code,
                "cluster_summary": cl.cluster_summary,
                "member_count": cl.member_count,
                "algorithm": cl.clustering_algorithm,
                "cohesion_score": cl.cohesion_score,
                "is_small_sample_suppressed": bool(cl.is_small_sample_suppressed),
            }
            for cl in ml_clusters
        ],
        "administrative_anomalies": [
            {
                "anomaly_id": a.anomaly_id,
                "office_name": a.office_name,
                "service_name": a.service_name,
                "anomaly_type": a.anomaly_type,
                "detection_method": a.detection_method,
                "observed_value": a.observed_value,
                "baseline_value": a.baseline_value,
                "anomaly_score": a.anomaly_score,
                "review_status": a.review_status,
                "explanation_text": a.explanation_text,
            }
            for a in ml_anomalies
        ],
        "emerging_themes": (emerging_summary.get("emerging_themes") or [])[:5],
        "emerging_analysis_mode": emerging_summary.get("analysis_mode"),
        "note": "ML classifications, semantic clusters, and Isolation Forest anomalies supplement diagnostics without modifying the 5-indicator Transparency Index formula.",
    }

    return {
        "data_source_label": source_classification.lower(),
        "source_classification": source_classification,
        "period": period,
        "config_version": cfg["config_version"],
        "total_indicator_records": len(filtered),
        "data_completeness_pct": completeness_pct,
        "missing_indicator_cells": missing_cells,
        "dominant_drivers_summary": [{"indicator": k, "office_count": v} for k, v in dominant_driver_counts.most_common()],
        "anonymized_grievance_totals": {
            "total_grievances": len(grievances),
            "total_rti_requests": rti_count,
            "small_sample_suppressed": len(grievances) < SMALL_SAMPLE_SUPPRESSION_THRESHOLD,
            "by_service": by_service_agg,
            "by_category": by_cat_agg,
        },
        "normalization_profile": norm_profile,
        "ai_explanation": ai_narrative,
        "findings": findings,
        "recommendations": recommendations,
        "ml_insights": ml_insights,
        "workflow_insights": workflow_aggregate_insights,
    }


def compute_weight_sensitivity_analysis(
    db: Session,
    *,
    period: str = "2026-Q4",
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
) -> Dict[str, Any]:
    """Evaluate ranking stability and top-office changes across alternative weight profiles."""
    profiles = {
        "baseline_30_25_15_15_15": DEFAULT_WEIGHTS,
        "sla_heavy_50_20_10_10_10": {"breach_rate": 0.50, "complaint_density": 0.20, "rti_pattern": 0.10, "digitization_gap": 0.10, "processing_variance": 0.10},
        "citizen_feedback_heavy_20_40_20_10_10": {"breach_rate": 0.20, "complaint_density": 0.40, "rti_pattern": 0.20, "digitization_gap": 0.10, "processing_variance": 0.10},
        "equal_weights_20_each": {"breach_rate": 0.20, "complaint_density": 0.20, "rti_pattern": 0.20, "digitization_gap": 0.20, "processing_variance": 0.20},
    }
    results = {}
    base_order: List[Tuple[str, str]] = []
    for name, w in profiles.items():
        rep = compute_transparency_index_report(db, weights=w, period=period, source_classification=source_classification)
        top_ranks = [(r["office_name"], r["service_name"]) for r in rep["by_office"][:10]]
        if name == "baseline_30_25_15_15_15":
            base_order = top_ranks
        overlap = len(set(top_ranks[:3]) & set(base_order[:3])) if base_order else 0
        rank_shifts = sum(1 for idx, key in enumerate(top_ranks) if key in base_order and base_order.index(key) != idx)
        results[name] = {
            "weights": w,
            "overall_score": rep["overall"]["score"],
            "top_3_offices": [f"{r['office_name']} ({r['service_name']}): {r['score']}" for r in rep["by_office"][:3]],
            "top_3_overlap_with_baseline": overlap,
            "rank_positions_shifted_in_top10": rank_shifts,
        }
    return {"period": period, "source_classification": source_classification, "profiles": results}
