"""Generate docs/database_dictionary.md by introspecting all SQLAlchemy ORM tables."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.models  # noqa: F401
from app.database import Base

DOMAIN_MAP = {
    "users": "Core Auth & RBAC",
    "roles": "Core Auth & RBAC",
    "departments": "Core Governance Catalog",
    "services": "Core Governance Catalog",
    "offices": "Core Governance Catalog",
    "complaints": "Module A — Citizen Grievance & RTI",
    "grievances": "Module A — Citizen Grievance & RTI",
    "service_applications": "Module A — Citizen Grievance & RTI",
    "rti_requests": "Module A — Citizen Grievance & RTI",
    "chat_sessions": "Module A — Citizen Assistant",
    "chat_messages": "Module A — Citizen Assistant",
    "notifications": "Module A — Citizen Notifications",
    "official_websites": "Website Registry & Navigation",
    "knowledge_documents": "Verified Knowledge Base (RAG)",
    "knowledge_chunks": "Verified Knowledge Base (RAG)",
    "knowledge_ingestion_jobs": "Verified Knowledge Base (RAG)",
    "holiday_calendar": "Sakala Deterministic Calendar",
    "dataset_imports": "Dataset Ingestion & Provenance",
    "data_sources": "Dataset Ingestion & Provenance",
    "service_transactions": "Dataset Ingestion & Provenance",
    "transparency_indicators": "Module B — Transparency Index & ML",
    "transparency_scores": "Module B — Transparency Index & ML",
    "scoring_configurations": "Module B — Transparency Index & ML",
    "complaint_classifications": "Module B — Transparency Index & ML",
    "rti_classifications": "Module B — Transparency Index & ML",
    "complaint_clusters": "Module B — Transparency Index & ML",
    "administrative_anomalies": "Module B — Transparency Index & ML",
    "ml_model_registry": "Module B — Transparency Index & ML",
    "ml_training_runs": "Module B — Transparency Index & ML",
    "workflow_definitions": "Module C — Workflow & Process Mining",
    "workflow_events": "Module C — Workflow & Process Mining",
    "file_movement_reconstructions": "Module C — Workflow & Process Mining",
    "stage_dwell_stats": "Module C — Workflow & Process Mining",
    "workflow_bottlenecks": "Module C — Workflow & Process Mining",
    "file_analytics_records": "Module C — Workflow & Process Mining",
    "integrated_assessments": "Cross-Module Intelligence",
    "governance_recommendations": "Cross-Module Intelligence",
    "governance_interventions": "Cross-Module Intelligence",
    "governance_assistant_logs": "Cross-Module Intelligence",
    "consent_records": "DPDP Privacy & Security Governance",
    "data_retention_policies": "DPDP Privacy & Security Governance",
    "privacy_requests": "DPDP Privacy & Security Governance",
    "security_incidents": "DPDP Privacy & Security Governance",
    "audit_logs": "DPDP Privacy & Security Governance",
    "analytics_records": "Legacy Analytics Records",
}

PII_COLUMNS = {"email", "password", "phone", "aadhaar", "citizen_name", "address", "grievance_text", "description"}


def main() -> None:
    tables = list(Base.metadata.sorted_tables)
    total_fks = sum(len(t.foreign_keys) for t in tables)
    total_idx = sum(len(t.indexes) for t in tables)
    total_cols = sum(len(t.columns) for t in tables)

    lines = [
        "# Janadrishti — Complete Relational Database Dictionary (46 Tables)",
        "",
        f"**Schema Totals (ORM Introspected):** `{len(tables)}` tables | `{total_cols}` columns | `{total_fks}` foreign keys | `{total_idx}` indexes.",
        "**Engine Compatibility:** SQLite (development/testing) and MySQL 8.0 (`utf8mb4` / `utf8mb4_unicode_ci` DDL verified).",
        "",
        "## Table Inventory Summary",
        "",
        "| # | Table Name | Domain | Columns | Foreign Keys | Indexes | Primary Key |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for idx, t in enumerate(tables, 1):
        pks = ", ".join(c.name for c in t.primary_key.columns)
        dom = DOMAIN_MAP.get(t.name, "Platform Support")
        lines.append(f"| {idx} | `{t.name}` | {dom} | {len(t.columns)} | {len(t.foreign_keys)} | {len(t.indexes)} | `{pks}` |")

    lines.append("")
    lines.append("## Detailed Table-by-Table Column Specifications")
    lines.append("")
    for t in tables:
        dom = DOMAIN_MAP.get(t.name, "Platform Support")
        lines.append(f"### `{t.name}` ({dom})")
        lines.append("")
        lines.append("| Column | Type | Nullable | PK / FK | Sensitivity |")
        lines.append("|---|---|---|---|---|")
        pk_cols = {c.name for c in t.primary_key.columns}
        fk_map = {fk.parent.name: f"FK -> `{fk.column.table.name}.{fk.column.name}`" for fk in t.foreign_keys}
        for col in t.columns:
            flags = []
            if col.name in pk_cols:
                flags.append("PK")
            if col.name in fk_map:
                flags.append(fk_map[col.name])
            if col.unique:
                flags.append("UNIQUE")
            sens = "Confidential/PII" if any(p in col.name.lower() for p in PII_COLUMNS) else "Operational"
            lines.append(f"| `{col.name}` | `{col.type}` | {'Yes' if col.nullable else 'No'} | {', '.join(flags) or '—'} | {sens} |")
        if t.indexes:
            idx_names = ", ".join(f"`{ix.name}` ({','.join(c.name for c in ix.columns)})" for ix in t.indexes)
            lines.append(f"\n*Indexes:* {idx_names}\n")
        lines.append("")

    out_path = ROOT_DIR / "docs" / "database_dictionary.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out_path} ({len(tables)} tables, {total_cols} cols, {total_fks} FKs, {total_idx} indexes)")


if __name__ == "__main__":
    main()
