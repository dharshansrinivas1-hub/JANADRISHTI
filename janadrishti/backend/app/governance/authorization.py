"""Centralized Cross-Module Authorization Gateway for Phase 8 Governance Intelligence."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from app.models import User


def normalize_role(raw_role: Optional[str]) -> str:
    r = (raw_role or "CITIZEN").strip().upper()
    if r in ("OFFICER", "OVERSIGHT_OFFICER"):
        return "oversight_officer"
    if r == "ADMIN":
        return "admin"
    if r == "CITIZEN":
        return "citizen"
    return r.lower()

TIER_PUBLIC_CITIZEN = "PUBLIC_CITIZEN"
TIER_OVERSIGHT_STANDARD = "OVERSIGHT_STANDARD"
TIER_OVERSIGHT_MODULE_C = "OVERSIGHT_MODULE_C"
TIER_ADMIN_MONITORING = "ADMIN_MONITORING"

SMALL_SAMPLE_THRESHOLD = 5

MODULE_C_ALLOWED_SOURCES = {
    "AUTHORIZED_INTERNAL_GOVERNMENT",
    "SYNTHETIC_DEMONSTRATION",
}

RESTRICTED_MODULE_C_MARKERS = {
    "MODULE_C_WORKFLOW",
    "desk",
    "officer",
    "fifo_deviation",
    "rework_classification",
    "workflow_event",
    "bottle_neck",
    "bottleneck",
    "intervention",
    "private_grievance",
}


@dataclass(frozen=True)
class AuthorizationContext:
    user_id: int
    role: str
    tier: str
    allowed_sources: List[str] = field(default_factory=list)
    can_access_module_a_consented: bool = False
    can_access_module_b: bool = False
    can_access_module_c: bool = False
    can_access_admin_monitoring: bool = False
    can_manage_interventions: bool = False
    privacy_suppression_threshold: int = SMALL_SAMPLE_THRESHOLD


def resolve_authorization_context(
    user: Optional[User],
    requested_source: Optional[str] = None,
) -> AuthorizationContext:
    """
    Resolve strict least-privilege authorization context for cross-module queries.
    - citizen: PUBLIC_CITIZEN (verified public aggregate summaries only; no Module C / no private data)
    - admin: ADMIN_MONITORING (system health, dataset freshness, calculation run telemetry, no confidential Module C desk/file rows)
    - oversight_officer: OVERSIGHT_MODULE_C (full anonymized Module A/B/C analytical scope; zero PII)
    """
    if user is None:
        return AuthorizationContext(
            user_id=0,
            role="anonymous",
            tier=TIER_PUBLIC_CITIZEN,
            allowed_sources=["VERIFIED_PUBLIC_GOVERNMENT"],
        )

    role = normalize_role(getattr(user, "role", "CITIZEN"))
    has_module_c = bool(getattr(user, "file_analytics_authorized", False))
    if role == "oversight_officer":
        return AuthorizationContext(
            user_id=int(user.id),
            role=role,
            tier=TIER_OVERSIGHT_MODULE_C if has_module_c else TIER_OVERSIGHT_STANDARD,
            allowed_sources=[
                "VERIFIED_PUBLIC_GOVERNMENT",
                "AUTHORIZED_INTERNAL_GOVERNMENT",
                "CONSENTED_CITIZEN_DATA",
                "SYNTHETIC_DEMONSTRATION",
            ] if has_module_c else [
                "VERIFIED_PUBLIC_GOVERNMENT",
                "CONSENTED_CITIZEN_DATA",
                "SYNTHETIC_DEMONSTRATION",
            ],
            can_access_module_a_consented=True,
            can_access_module_b=True,
            can_access_module_c=has_module_c,
            can_access_admin_monitoring=False,
            can_manage_interventions=True,
            privacy_suppression_threshold=SMALL_SAMPLE_THRESHOLD,
        )

    if role == "admin":
        return AuthorizationContext(
            user_id=int(user.id),
            role=role,
            tier=TIER_ADMIN_MONITORING,
            allowed_sources=[
                "VERIFIED_PUBLIC_GOVERNMENT",
                "SYNTHETIC_DEMONSTRATION",
            ],
            can_access_module_a_consented=False,
            can_access_module_b=False,
            can_access_module_c=False,
            can_access_admin_monitoring=True,
            can_manage_interventions=False,
            privacy_suppression_threshold=SMALL_SAMPLE_THRESHOLD,
        )

    # Default citizen / lowest privilege
    return AuthorizationContext(
        user_id=int(user.id),
        role=role,
        tier=TIER_PUBLIC_CITIZEN,
        allowed_sources=["VERIFIED_PUBLIC_GOVERNMENT"],
        can_access_module_a_consented=False,
        can_access_module_b=False,
        can_access_module_c=False,
        can_access_admin_monitoring=False,
        can_manage_interventions=False,
        privacy_suppression_threshold=SMALL_SAMPLE_THRESHOLD,
    )


def assert_source_allowed(ctx: AuthorizationContext, source_classification: str) -> bool:
    src = (source_classification or "").strip().upper()
    if ctx.tier == TIER_PUBLIC_CITIZEN:
        return src == "VERIFIED_PUBLIC_GOVERNMENT"
    return src in ctx.allowed_sources


def filter_evidence_for_context(
    evidence_objects: List[Dict[str, Any]],
    ctx: AuthorizationContext,
) -> List[Dict[str, Any]]:
    """Strip any evidence unit exceeding caller authorization scope or privacy sample threshold."""
    allowed: List[Dict[str, Any]] = []
    for ev in evidence_objects:
        scope = (ev.get("authorization_scope") or TIER_OVERSIGHT_MODULE_C).strip()
        origin = (ev.get("originating_module") or "").upper()
        src = (ev.get("source_classification") or "SYNTHETIC_DEMONSTRATION").upper()
        metric_type = (ev.get("metric_type") or "").lower()

        if not assert_source_allowed(ctx, src):
            continue

        if ctx.tier == TIER_PUBLIC_CITIZEN:
            if origin == "MODULE_C_WORKFLOW" or scope != TIER_PUBLIC_CITIZEN:
                continue
            if any(m in metric_type for m in ("desk", "fifo", "rework", "workflow", "anomaly")):
                continue

        if ctx.tier == TIER_ADMIN_MONITORING:
            # Admin monitoring sees metadata/freshness/system counts, not internal Module C step analytics
            if origin == "MODULE_C_WORKFLOW" and scope == TIER_OVERSIGHT_MODULE_C:
                continue

        if ctx.tier == TIER_OVERSIGHT_STANDARD and origin == "MODULE_C_WORKFLOW":
            continue

        sample = ev.get("sample_size")
        if sample is not None and 0 < int(sample) < ctx.privacy_suppression_threshold and ctx.tier == TIER_PUBLIC_CITIZEN:
            # Never expose small-cohort public citizen records (<5)
            continue

        allowed.append(ev)
    return allowed


def build_cache_key(
    ctx: AuthorizationContext,
    input_signature: str,
    office: Optional[str],
    service: Optional[str],
    period: Optional[str],
    source_classification: Optional[str],
) -> str:
    """Scope cache keys by authorization tier + dimensions so privileged results never leak across roles."""
    return (
        f"{ctx.tier}|{source_classification or 'AUTO'}|{period or 'ALL'}|"
        f"{(office or 'ALL').lower()}|{(service or 'ALL').lower()}|{input_signature[:24]}"
    )
