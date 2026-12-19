"""Phase 5 Dedicated Indicator Normalization & Versioned Scoring Configuration Service."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models import AuditLog, TransparencyScoringConfig

DEFAULT_WEIGHTS: Dict[str, float] = {
    "breach_rate": 0.30,
    "complaint_density": 0.25,
    "rti_pattern": 0.15,
    "digitization_gap": 0.15,
    "processing_variance": 0.15,
}

DEFAULT_RISK_THRESHOLDS: Dict[str, float] = {
    "low_max": 20.0,
    "moderate_max": 40.0,
    "elevated_max": 60.0,
    "high_max": 80.0,
}

DEFAULT_NORMALIZATION_PROFILE: Dict[str, Dict[str, Any]] = {
    "breach_rate": {
        "raw_unit": "%",
        "method": "fixed_linear_cap",
        "min_ref": 0.0,
        "max_ref": 50.0,
        "note": "0% eligible SLA breaches maps to 0; >=50% breach rate maps to 100 (fixed reference cap).",
    },
    "complaint_density": {
        "raw_unit": "complaints_per_1000_txns",
        "method": "fixed_linear_cap",
        "min_ref": 0.0,
        "max_ref": 100.0,
        "note": "0 eligible complaints/1k txns maps to 0; >=100/1k maps to 100 (never conflated with %).",
    },
    "rti_pattern": {
        "raw_unit": "%",
        "method": "fixed_linear_cap",
        "min_ref": 0.0,
        "max_ref": 80.0,
        "note": "Proportion of eligible RTI filings seeking file status/delays/reasons; >=80% maps to 100.",
    },
    "digitization_gap": {
        "raw_unit": "%",
        "method": "direct_percentage",
        "min_ref": 0.0,
        "max_ref": 100.0,
        "note": "Weighted share of non-digital applicable workflow stages (manual=1.0, partial=0.5).",
    },
    "processing_variance": {
        "raw_unit": "CV_%",
        "method": "fixed_linear_cap",
        "min_ref": 0.0,
        "max_ref": 100.0,
        "note": "Coefficient of Variation (StdDev/Mean * 100); CV >= 100% maps to 100.",
    },
}


def validate_weights(weights: Optional[Dict[str, float]]) -> Dict[str, float]:
    """Validate indicator weights are non-negative and sum strictly to 100% (1.0)."""
    if not weights:
        return dict(DEFAULT_WEIGHTS)
    w = {k: float(weights.get(k, DEFAULT_WEIGHTS[k])) for k in DEFAULT_WEIGHTS}
    if any(v < 0 for v in w.values()):
        raise ValueError("Indicator weights cannot be negative.")
    total = round(sum(w.values()), 4)
    if abs(total - 100.0) <= 0.05:
        w = {k: round(v / 100.0, 4) for k, v in w.items()}
        total = round(sum(w.values()), 4)
    if abs(total - 1.0) > 0.02:
        raise ValueError(f"Indicator weights must sum to 100% (1.0). Received sum={total}.")
    return w


def validate_thresholds(thresholds: Optional[Dict[str, float]]) -> Dict[str, float]:
    """Validate strictly ascending risk classification boundaries."""
    if not thresholds:
        return dict(DEFAULT_RISK_THRESHOLDS)
    th = {
        "low_max": float(thresholds.get("low_max", DEFAULT_RISK_THRESHOLDS["low_max"])),
        "moderate_max": float(thresholds.get("moderate_max", DEFAULT_RISK_THRESHOLDS["moderate_max"])),
        "elevated_max": float(thresholds.get("elevated_max", DEFAULT_RISK_THRESHOLDS["elevated_max"])),
        "high_max": float(thresholds.get("high_max", DEFAULT_RISK_THRESHOLDS["high_max"])),
    }
    if not (0.0 < th["low_max"] < th["moderate_max"] < th["elevated_max"] < th["high_max"] <= 100.0):
        raise ValueError("Risk thresholds must strictly increase within (0, 100].")
    return th


def normalize_indicator_value(
    indicator_key: str,
    raw_value: Optional[float],
    *,
    normalization_profile: Optional[Dict[str, Dict[str, Any]]] = None,
    config_version: str = "v1.0-default",
) -> Dict[str, Any]:
    """Normalize a raw indicator value onto a 0–100 scale without ever converting None to 0."""
    profile_map = normalization_profile or DEFAULT_NORMALIZATION_PROFILE
    spec = profile_map.get(indicator_key, DEFAULT_NORMALIZATION_PROFILE[indicator_key])
    min_ref = float(spec.get("min_ref", 0.0))
    max_ref = float(spec.get("max_ref", 100.0))
    now_iso = datetime.now(timezone.utc).isoformat()

    if raw_value is None:
        return {
            "raw_value": None,
            "raw_unit": spec["raw_unit"],
            "normalized_score": None,
            "method": spec["method"],
            "thresholds": {"min_ref": min_ref, "max_ref": max_ref},
            "config_version": config_version,
            "calculated_at": now_iso,
        }

    val = float(raw_value)
    span = max(max_ref - min_ref, 1e-9)
    scaled = ((val - min_ref) / span) * 100.0
    clamped = round(max(0.0, min(100.0, scaled)), 2)

    return {
        "raw_value": round(val, 4),
        "raw_unit": spec["raw_unit"],
        "normalized_score": clamped,
        "method": spec["method"],
        "thresholds": {"min_ref": min_ref, "max_ref": max_ref},
        "config_version": config_version,
        "calculated_at": now_iso,
    }


def get_active_scoring_config(db: Session) -> Dict[str, Any]:
    """Retrieve currently active versioned scoring configuration, creating v1.0-default safely if none exists."""
    row = (
        db.query(TransparencyScoringConfig)
        .filter(TransparencyScoringConfig.is_active.is_(True))
        .order_by(TransparencyScoringConfig.config_id.desc())
        .first()
    )
    if not row:
        row = TransparencyScoringConfig(
            config_version="v1.0-default",
            weights_json=json.dumps(DEFAULT_WEIGHTS),
            normalization_profile_json=json.dumps(DEFAULT_NORMALIZATION_PROFILE),
            risk_thresholds_json=json.dumps(DEFAULT_RISK_THRESHOLDS),
            min_evidence_coverage_pct=55.0,
            min_sample_size=30,
            partial_digital_weight=0.5,
            is_active=True,
            config_note="Initial MCA Project baseline scoring & normalization profile (not an official government standard).",
        )
        db.add(row)
        db.commit()
        db.refresh(row)

    return {
        "config_id": row.config_id,
        "config_version": row.config_version,
        "weights": json.loads(row.weights_json),
        "normalization_profile": json.loads(row.normalization_profile_json),
        "risk_thresholds": json.loads(row.risk_thresholds_json),
        "min_evidence_coverage_pct": float(row.min_evidence_coverage_pct or 55.0),
        "min_sample_size": int(row.min_sample_size or 30),
        "partial_digital_weight": float(row.partial_digital_weight if row.partial_digital_weight is not None else 0.5),
        "config_note": row.config_note,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def save_scoring_config_version(
    db: Session,
    *,
    weights: Optional[Dict[str, float]] = None,
    normalization_profile: Optional[Dict[str, Dict[str, Any]]] = None,
    risk_thresholds: Optional[Dict[str, float]] = None,
    min_evidence_coverage_pct: float = 55.0,
    min_sample_size: int = 30,
    partial_digital_weight: float = 0.5,
    config_note: Optional[str] = None,
    actor_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Persist a new versioned scoring & normalization configuration without overwriting history."""
    clean_weights = validate_weights(weights)
    clean_thresholds = validate_thresholds(risk_thresholds)

    merged_norm = {k: dict(v) for k, v in DEFAULT_NORMALIZATION_PROFILE.items()}
    if normalization_profile:
        for k, spec in normalization_profile.items():
            if k not in merged_norm or not isinstance(spec, dict):
                continue
            min_r = float(spec.get("min_ref", merged_norm[k]["min_ref"]))
            max_r = float(spec.get("max_ref", merged_norm[k]["max_ref"]))
            if max_r <= min_r:
                raise ValueError(f"Normalization max_ref must exceed min_ref for '{k}'.")
            merged_norm[k]["min_ref"] = min_r
            merged_norm[k]["max_ref"] = max_r
            if spec.get("note"):
                merged_norm[k]["note"] = str(spec["note"])[:240]

    if not (0.0 <= float(partial_digital_weight) <= 1.0):
        raise ValueError("partial_digital_weight must lie within [0.0, 1.0].")
    if not (0.0 <= float(min_evidence_coverage_pct) <= 100.0):
        raise ValueError("min_evidence_coverage_pct must lie within [0.0, 100.0].")
    if int(min_sample_size) < 1:
        raise ValueError("min_sample_size must be at least 1.")

    count = db.query(TransparencyScoringConfig).count()
    version_tag = f"v{count + 1}.0-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

    db.query(TransparencyScoringConfig).update({"is_active": False})
    row = TransparencyScoringConfig(
        config_version=version_tag,
        weights_json=json.dumps(clean_weights),
        normalization_profile_json=json.dumps(merged_norm),
        risk_thresholds_json=json.dumps(clean_thresholds),
        min_evidence_coverage_pct=float(min_evidence_coverage_pct),
        min_sample_size=int(min_sample_size),
        partial_digital_weight=float(partial_digital_weight),
        is_active=True,
        config_note=config_note or "Updated via System/Oversight configuration",
        created_by=actor_id,
    )
    db.add(row)
    db.add(AuditLog(user_id=actor_id, action=f"TRANSPARENCY_CONFIG_UPDATED:{version_tag}"))
    db.commit()
    db.refresh(row)
    return get_active_scoring_config(db)


def list_scoring_config_history(db: Session) -> List[Dict[str, Any]]:
    rows = db.query(TransparencyScoringConfig).order_by(TransparencyScoringConfig.config_id.desc()).all()
    return [
        {
            "config_id": r.config_id,
            "config_version": r.config_version,
            "weights": json.loads(r.weights_json),
            "normalization_profile": json.loads(r.normalization_profile_json),
            "risk_thresholds": json.loads(r.risk_thresholds_json),
            "min_evidence_coverage_pct": float(r.min_evidence_coverage_pct or 55.0),
            "min_sample_size": int(r.min_sample_size or 30),
            "partial_digital_weight": float(r.partial_digital_weight if r.partial_digital_weight is not None else 0.5),
            "is_active": bool(r.is_active),
            "config_note": r.config_note,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
