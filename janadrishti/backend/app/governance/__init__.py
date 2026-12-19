"""Phase 8 Integrated GenAI Governance Intelligence and Cross-Module Analytics package."""

from app.governance.dimensions import (
    CANONICAL_PERIOD_RE,
    assert_strict_compatibility,
    normalize_department,
    normalize_office_name,
    normalize_period,
    normalize_service_name,
    normalize_source_classification,
    normalize_workflow_version,
)
from app.governance.authorization import (
    TIER_ADMIN_MONITORING,
    TIER_OVERSIGHT_MODULE_C,
    TIER_OVERSIGHT_STANDARD,
    TIER_PUBLIC_CITIZEN,
    AuthorizationContext,
    resolve_authorization_context,
)

__all__ = [
    "CANONICAL_PERIOD_RE",
    "AuthorizationContext",
    "TIER_ADMIN_MONITORING",
    "TIER_OVERSIGHT_MODULE_C",
    "TIER_OVERSIGHT_STANDARD",
    "TIER_PUBLIC_CITIZEN",
    "assert_strict_compatibility",
    "normalize_department",
    "normalize_office_name",
    "normalize_period",
    "normalize_service_name",
    "normalize_source_classification",
    "normalize_workflow_version",
    "resolve_authorization_context",
]
