"""Phase 2 Dataset Ingestion, Validation, Anonymization, Staging & Transactional Import Service."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import Workbook, load_workbook
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    DatasetImport,
    Department,
    Grievance,
    Office,
    RtiRequest,
    Service,
    ServiceTransaction,
    TransparencyIndicator,
    User,
    WorkflowDefinition,
    WorkflowEvent,
)
from app.security import anonymize_citizen_text, sanitize_untrusted_text

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMPORT_ROWS = 5000

SOURCE_CLASSIFICATIONS: Dict[str, str] = {
    "VERIFIED_PUBLIC_GOVERNMENT": "Verified public government data",
    "AUTHORIZED_INTERNAL_GOVERNMENT": "Authorized internal government data",
    "CONSENTED_CITIZEN_DATA": "Consented citizen-provided data",
    "SYNTHETIC_DEMONSTRATION": "Synthetic demonstration data",
}

DATASET_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "government_offices": {
        "label": "Government Office Records",
        "required_columns": ["office_code", "office_name", "department_name", "district"],
        "optional_columns": ["jurisdiction", "office_type", "is_active"],
        "sample_row": {
            "office_code": "KA-BLR-SOUTH-REV",
            "office_name": "Tahsildar Office, Bengaluru South",
            "department_name": "Revenue Department",
            "district": "Bengaluru Urban",
            "jurisdiction": "Bengaluru South Taluk",
            "office_type": "Taluk Office",
            "is_active": "true",
        },
    },
    "service_transactions": {
        "label": "Government Service Transactions",
        "required_columns": [
            "application_ref_pseudo",
            "service_code",
            "office_code",
            "application_date",
            "application_status",
        ],
        "optional_columns": [
            "applicable_deadline_days",
            "expected_completion_date",
            "completion_date",
            "processing_duration_days",
            "verified_rule_ref",
        ],
        "sample_row": {
            "application_ref_pseudo": "PSEUDO-TXN-2026-0001",
            "service_code": "REV_INCOME_CERT",
            "office_code": "KA-MYS-URB-REV",
            "application_date": "2026-10-01",
            "application_status": "COMPLETED",
            "applicable_deadline_days": 7,
            "expected_completion_date": "2026-10-08",
            "completion_date": "2026-10-06",
            "processing_duration_days": 5,
            "verified_rule_ref": "Sakala-2011-REV-02",
        },
    },
    "sakala_statistics": {
        "label": "Sakala Application Statistics",
        "required_columns": ["department", "district", "office_name", "service_name", "period_label", "breach_rate_score", "sample_size"],
        "optional_columns": ["processing_variance_score", "office_code"],
        "sample_row": {
            "department": "Revenue Department",
            "district": "Mysuru",
            "office_name": "Tahsildar Office, Mysuru Urban",
            "service_name": "Income Certificate",
            "period_label": "2026-Q4",
            "breach_rate_score": 10.5,
            "sample_size": 420,
            "processing_variance_score": 12.0,
            "office_code": "KA-MYS-URB-REV",
        },
    },
    "grievance_records": {
        "label": "Grievance Records (Anonymized / Consented)",
        "required_columns": ["subject", "department", "grievance_text", "status"],
        "optional_columns": ["service_code", "complaint_category", "office_code", "document_language"],
        "sample_row": {
            "subject": "Delay in Khata transfer beyond SLA",
            "department": "Municipal Administration / BBMP",
            "grievance_text": "Application pending beyond statutory Sakala timeline without inspection update.",
            "status": "DELAYED",
            "service_code": "BBMP_KHATA",
            "complaint_category": "SLA_DELAY",
            "office_code": "KA-BLR-JAY-BBMP",
            "document_language": "en",
        },
    },
    "rti_records": {
        "label": "RTI Records (Anonymized)",
        "required_columns": ["public_authority", "department", "subject", "generated_rti", "status"],
        "optional_columns": ["submitted_at", "response_deadline", "office_code", "document_language"],
        "sample_row": {
            "public_authority": "Public Information Officer, BBMP",
            "department": "Municipal Administration / BBMP",
            "subject": "Status of pending Khata file queue",
            "generated_rti": "Requesting statistical file pendency count for October 2026 under Section 6(1).",
            "status": "SUBMITTED",
            "submitted_at": "2026-10-15",
            "response_deadline": "2026-11-14",
            "office_code": "KA-BLR-JAY-BBMP",
            "document_language": "en",
        },
    },
    "digitization_coverage": {
        "label": "Digitization Coverage Records",
        "required_columns": ["department", "district", "office_name", "service_name", "period_label", "digitization_gap_score"],
        "optional_columns": ["sample_size", "office_code"],
        "sample_row": {
            "department": "Revenue Department",
            "district": "Belagavi",
            "office_name": "Tahsildar Office, Belagavi Rural",
            "service_name": "Caste Certificate",
            "period_label": "2026-Q4",
            "digitization_gap_score": 28.0,
            "sample_size": 210,
            "office_code": "KA-BLG-RUR-REV",
        },
    },
    "workflow_definitions": {
        "label": "Approved Workflow Definitions",
        "required_columns": ["workflow_code", "service_name", "effective_date", "mandatory_stages", "permitted_transitions"],
        "optional_columns": ["service_code", "workflow_version", "optional_stages", "expected_durations", "authorized_exceptions"],
        "sample_row": {
            "workflow_code": "WF-REV-INCOME-V1",
            "service_name": "Income Certificate",
            "effective_date": "2026-01-01",
            "mandatory_stages": ["RECEIVED", "VA_VERIFICATION", "TAHSILDAR_APPROVAL"],
            "permitted_transitions": {"RECEIVED": ["VA_VERIFICATION"], "VA_VERIFICATION": ["TAHSILDAR_APPROVAL"]},
            "service_code": "REV_INCOME_CERT",
            "workflow_version": "1.0",
            "optional_stages": ["FIELD_INQUIRY"],
            "expected_durations": {"RECEIVED": 1, "VA_VERIFICATION": 3, "TAHSILDAR_APPROVAL": 3},
            "authorized_exceptions": ["AUTH_EX_RESUBMIT"],
        },
    },
    "file_movement_events": {
        "label": "File-Movement Event Records",
        "required_columns": ["file_ref_pseudo", "workflow_code", "stage_id", "event_timestamp", "entry_timestamp"],
        "optional_columns": ["stage_order", "exit_timestamp", "officer_role", "exception_ref", "office_code"],
        "sample_row": {
            "file_ref_pseudo": "FILE-PSEUDO-2026-01",
            "workflow_code": "WF-REV-INCOME-V1",
            "stage_id": "RECEIVED",
            "event_timestamp": "2026-10-01T09:30:00",
            "entry_timestamp": "2026-10-01T09:30:00",
            "stage_order": 1,
            "exit_timestamp": "2026-10-01T17:00:00",
            "officer_role": "Nadakacheri Counter",
            "exception_ref": "",
            "office_code": "KA-MYS-URB-REV",
        },
    },
}

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_FORBIDDEN_RAW_PII_COLS = {"aadhaar", "aadhaar_number", "pan", "pan_number", "mobile", "phone_number", "citizen_email"}
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def neutralize_formula_cell(value: Any) -> Any:
    """Prevent CSV/Excel formula injection (DDE/CWE-1236) on spreadsheet cells."""
    if not isinstance(value, str):
        return value
    stripped = value.lstrip(" ")
    if stripped.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def _parse_iso_date(val: Any) -> Optional[date]:
    if not val:
        return None
    text = str(val).strip()
    if _ISO_DATE_RE.match(text):
        try:
            return datetime.strptime(text, "%Y-%m-%d").date()
        except ValueError:
            return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _parse_iso_datetime(val: Any) -> Optional[datetime]:
    if not val:
        return None
    text = str(val).strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _parse_json_or_list(val: Any, default: Any) -> Tuple[Any, bool]:
    if val is None or val == "":
        return default, True
    if isinstance(val, (list, dict)):
        return val, True
    try:
        return json.loads(str(val)), True
    except Exception:
        if isinstance(default, list) and "," in str(val):
            return [x.strip() for x in str(val).split(",") if x.strip()], True
        return default, False


def _detect_and_redact_pii(text: str) -> Tuple[str, bool]:
    cleaned = sanitize_untrusted_text(text, max_len=4000)
    redacted = anonymize_citizen_text(cleaned)
    return redacted, redacted != cleaned


def generate_template_bytes(category: str, fmt: str) -> Tuple[bytes, str, str]:
    """Generate downloadable CSV, XLSX, or JSON import template safely."""
    if category not in DATASET_TEMPLATES:
        raise ValueError(f"Unsupported dataset category: {category}")
    tpl = DATASET_TEMPLATES[category]
    sample = tpl["sample_row"]
    cols = tpl["required_columns"] + tpl["optional_columns"]
    fmt = fmt.lower().strip()

    if fmt == "json":
        payload = json.dumps([sample], ensure_ascii=False, indent=2).encode("utf-8")
        return payload, "application/json", f"{category}_template.json"

    if fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = category[:31]
        ws.append(cols)
        row_vals = []
        for col in cols:
            v = sample.get(col, "")
            if isinstance(v, (list, dict)):
                v = json.dumps(v, ensure_ascii=False)
            row_vals.append(neutralize_formula_cell(v))
        ws.append(row_vals)
        buf = io.BytesIO()
        wb.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"{category}_template.xlsx",
        )

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(cols)
        row_vals = []
        for col in cols:
            v = sample.get(col, "")
            if isinstance(v, (list, dict)):
                v = json.dumps(v, ensure_ascii=False)
            row_vals.append(neutralize_formula_cell(v))
        writer.writerow(row_vals)
        return buf.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8", f"{category}_template.csv"

    raise ValueError("Unsupported template format. Use csv, xlsx, or json.")


def _parse_uploaded_rows(file_bytes: bytes, file_name: str) -> Tuple[List[Dict[str, Any]], str]:
    ext = (file_name.rsplit(".", 1)[-1] if "." in file_name else "").lower().strip()
    if ext not in {"csv", "xlsx", "json"}:
        raise ValueError("Unsupported file format. Only CSV, XLSX, and JSON files are accepted.")

    if ext == "json":
        try:
            decoded = file_bytes.decode("utf-8")
            parsed = json.loads(decoded)
        except Exception as exc:
            raise ValueError(f"Invalid UTF-8 JSON file: {exc}")
        if isinstance(parsed, dict) and "records" in parsed:
            parsed = parsed["records"]
        if not isinstance(parsed, list):
            raise ValueError("JSON dataset must be an array of record objects (or {records: [...]}).")
        rows = [dict(r) for r in parsed if isinstance(r, dict)]
        return rows, "json"

    if ext == "csv":
        try:
            text = file_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("CSV file must be UTF-8 encoded.")
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise ValueError("CSV header row is missing.")
        rows = []
        for row in reader:
            cleaned = {str(k).strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k is not None}
            if any(val not in (None, "") for val in cleaned.values()):
                rows.append(cleaned)
        return rows, "csv"

    # xlsx
    try:
        wb = load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
        ws = wb.active
        iter_rows = list(ws.iter_rows(values_only=True))
    except Exception as exc:
        raise ValueError(f"Invalid XLSX workbook: {exc}")
    if not iter_rows:
        raise ValueError("XLSX sheet is empty.")
    headers = [str(h).strip() if h is not None else "" for h in iter_rows[0]]
    rows = []
    for raw_r in iter_rows[1:]:
        row_dict = {}
        for idx, h in enumerate(headers):
            if not h:
                continue
            val = raw_r[idx] if idx < len(raw_r) else None
            if isinstance(val, datetime):
                val = val.isoformat()
            elif isinstance(val, date):
                val = val.isoformat()
            elif isinstance(val, str):
                val = val.strip()
            row_dict[h] = val
        if any(val not in (None, "") for val in row_dict.values()):
            rows.append(row_dict)
    return rows, "xlsx"


def _service_lookup_maps(db: Session) -> Tuple[Dict[str, Service], Dict[str, Service]]:
    by_code: Dict[str, Service] = {}
    by_name: Dict[str, Service] = {}
    for svc in db.query(Service).all():
        name_low = svc.service_name.lower()
        by_name[name_low] = svc
        # Map canonical short codes if present or derive deterministic lookup aliases
        aliases = {
            "BBMP_KHATA": "khata",
            "REV_INCOME_CERT": "income",
            "REV_CASTE_CERT": "caste",
            "MUNI_WATER": "water",
            "BBMP_PLAN": "building",
            "TRANS_DL": "driving",
            "FCS_RATION": "ration",
        }
        for code, token in aliases.items():
            if token in name_low:
                by_code[code] = svc
        by_code[str(svc.service_id)] = svc
    return by_code, by_name


def _validate_and_normalize_rows(
    db: Session,
    category: str,
    source_classification: str,
    raw_rows: List[Dict[str, Any]],
    *,
    preserve_deviations: bool = False,
) -> Dict[str, Any]:
    tpl = DATASET_TEMPLATES[category]
    required = tpl["required_columns"]
    warnings: List[str] = []

    if not raw_rows:
        raise ValueError("Uploaded dataset contains 0 data records.")
    if len(raw_rows) > MAX_IMPORT_ROWS:
        raise ValueError(f"Dataset exceeds per-upload row limit ({MAX_IMPORT_ROWS}).")

    present_cols = set().union(*(r.keys() for r in raw_rows))
    missing_cols = [c for c in required if c not in present_cols]
    if missing_cols:
        warnings.append(f"Missing mandatory columns in header: {', '.join(missing_cols)}")

    forbidden_cols = sorted(present_cols & _FORBIDDEN_RAW_PII_COLS)
    if forbidden_cols:
        warnings.append(
            f"Raw direct-identifier columns detected ({', '.join(forbidden_cols)}); rows containing raw identifiers are rejected for DPDP minimization."
        )

    offices_by_code = {o.office_code.strip().upper(): o for o in db.query(Office).all()}
    depts_by_name = {d.name.strip().lower(): d for d in db.query(Department).all()}
    svc_by_code, svc_by_name = _service_lookup_maps(db)
    wf_by_code = {w.workflow_code.strip().upper(): w for w in db.query(WorkflowDefinition).all()}

    existing_office_codes = set(offices_by_code.keys())
    existing_txn_refs = {r[0] for r in db.query(ServiceTransaction.application_ref_pseudo).all()}
    existing_wf_codes = set(wf_by_code.keys())
    existing_wf_events = {
        (r[0], r[1], r[2], r[3])
        for r in db.query(
            WorkflowEvent.file_ref_pseudo,
            WorkflowEvent.workflow_code,
            WorkflowEvent.stage_id,
            WorkflowEvent.entry_timestamp,
        ).all()
    }

    seen_keys: set[Any] = set()
    # Track last observed stage per file_ref inside current batch to verify workflow transitions
    batch_file_last_stage: Dict[str, Tuple[str, str]] = {}

    accepted: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    duplicate_count = 0
    pii_redacted_count = 0

    for idx, row in enumerate(raw_rows, start=1):
        errors: List[str] = []

        # Reject rows with non-empty forbidden raw PII columns
        raw_pii_hits = [c for c in forbidden_cols if row.get(c) not in (None, "")]
        if raw_pii_hits:
            errors.append(f"Direct personal identifier column populated: {', '.join(raw_pii_hits)}")

        for col in required:
            val = row.get(col)
            if val is None or (isinstance(val, str) and not val.strip()):
                errors.append(f"Missing mandatory field '{col}'")

        if errors:
            rejected.append({"row_number": idx, "reasons": errors, "raw": {k: neutralize_formula_cell(v) for k, v in row.items()}})
            continue

        norm: Dict[str, Any] = {"source_classification": source_classification}
        row_pii_redacted = False

        if category == "government_offices":
            code = str(row["office_code"]).strip().upper()
            if code in existing_office_codes or code in seen_keys:
                duplicate_count += 1
                errors.append(f"Duplicate office_code '{code}'")
            seen_keys.add(code)
            dept_name = sanitize_untrusted_text(str(row["department_name"]), 150)
            dept = depts_by_name.get(dept_name.lower())
            norm.update({
                "office_code": code,
                "office_name": sanitize_untrusted_text(str(row["office_name"]), 200),
                "department_id": dept.dept_id if dept else None,
                "department_name": dept.name if dept else dept_name,
                "district": sanitize_untrusted_text(str(row["district"]), 100),
                "jurisdiction": sanitize_untrusted_text(str(row.get("jurisdiction") or ""), 150) or None,
                "office_type": sanitize_untrusted_text(str(row.get("office_type") or ""), 80) or None,
                "is_active": str(row.get("is_active", "true")).strip().lower() not in {"false", "0", "no"},
            })

        elif category == "service_transactions":
            ref = sanitize_untrusted_text(str(row["application_ref_pseudo"]), 100)
            if ref in existing_txn_refs or ref in seen_keys:
                duplicate_count += 1
                errors.append(f"Duplicate application_ref_pseudo '{ref}'")
            seen_keys.add(ref)

            svc_code = str(row["service_code"]).strip()
            svc = svc_by_code.get(svc_code) or svc_by_name.get(svc_code.lower())
            if not svc:
                errors.append(f"Unknown service_code '{svc_code}'")

            off_code = str(row["office_code"]).strip().upper()
            office = offices_by_code.get(off_code)
            if not office:
                errors.append(f"Unknown office_code '{off_code}' (import office registry first)")

            app_dt = _parse_iso_date(row.get("application_date"))
            if not app_dt:
                errors.append("Invalid application_date (expected YYYY-MM-DD)")

            exp_dt = _parse_iso_date(row.get("expected_completion_date")) if row.get("expected_completion_date") else None
            if row.get("expected_completion_date") and not exp_dt:
                errors.append("Invalid expected_completion_date")

            comp_dt = _parse_iso_date(row.get("completion_date")) if row.get("completion_date") else None
            if row.get("completion_date") and not comp_dt:
                errors.append("Invalid completion_date")
            if app_dt and comp_dt and comp_dt < app_dt:
                errors.append("Inconsistent dates: completion_date precedes application_date")

            duration = row.get("processing_duration_days")
            parsed_duration: Optional[int] = None
            if duration not in (None, ""):
                try:
                    parsed_duration = int(duration)
                    if parsed_duration < 0:
                        errors.append("Negative processing_duration_days is invalid")
                except (TypeError, ValueError):
                    errors.append("Invalid processing_duration_days integer")
            elif app_dt and comp_dt:
                parsed_duration = (comp_dt - app_dt).days

            dl_days = row.get("applicable_deadline_days")
            parsed_dl: Optional[int] = None
            if dl_days not in (None, ""):
                try:
                    parsed_dl = int(dl_days)
                    if parsed_dl <= 0:
                        errors.append("applicable_deadline_days must be positive")
                except (TypeError, ValueError):
                    errors.append("Invalid applicable_deadline_days")
            elif svc:
                parsed_dl = svc.sakala_deadline_days

            sla_breached = None
            if parsed_duration is not None and parsed_dl is not None:
                sla_breached = parsed_duration > parsed_dl

            norm.update({
                "application_ref_pseudo": ref,
                "service_id": svc.service_id if svc else None,
                "service_code": svc_code,
                "office_id": office.office_id if office else None,
                "office_code": off_code,
                "application_date": app_dt.isoformat() if app_dt else "",
                "applicable_deadline_days": parsed_dl,
                "expected_completion_date": exp_dt.isoformat() if exp_dt else None,
                "completion_date": comp_dt.isoformat() if comp_dt else None,
                "application_status": sanitize_untrusted_text(str(row["application_status"]), 50).upper(),
                "processing_duration_days": parsed_duration,
                "sla_breached": sla_breached,
                "verified_rule_ref": sanitize_untrusted_text(str(row.get("verified_rule_ref") or ""), 120) or None,
            })

        elif category in {"sakala_statistics", "digitization_coverage"}:
            score_field = "breach_rate_score" if category == "sakala_statistics" else "digitization_gap_score"
            try:
                primary_score = float(row[score_field])
                if not 0.0 <= primary_score <= 100.0:
                    errors.append(f"{score_field} must be between 0 and 100")
            except (TypeError, ValueError):
                errors.append(f"Invalid numeric value for '{score_field}'")
                primary_score = 0.0

            variance_val = None
            if row.get("processing_variance_score") not in (None, ""):
                try:
                    variance_val = float(row["processing_variance_score"])
                    if not 0.0 <= variance_val <= 100.0:
                        errors.append("processing_variance_score must be between 0 and 100")
                except (TypeError, ValueError):
                    errors.append("Invalid processing_variance_score")

            sample_size = 0
            if row.get("sample_size") not in (None, ""):
                try:
                    sample_size = int(row["sample_size"])
                    if sample_size < 0:
                        errors.append("Negative sample_size is invalid")
                except (TypeError, ValueError):
                    errors.append("Invalid sample_size")

            off_code = str(row.get("office_code") or "").strip().upper()
            office = offices_by_code.get(off_code) if off_code else None
            if off_code and not office:
                errors.append(f"Unknown office_code '{off_code}'")

            dedup_key = (
                category,
                str(row["department"]).strip().lower(),
                str(row["office_name"]).strip().lower(),
                str(row["service_name"]).strip().lower(),
                str(row["period_label"]).strip().lower(),
            )
            if dedup_key in seen_keys:
                duplicate_count += 1
                errors.append("Duplicate indicator period row in dataset")
            seen_keys.add(dedup_key)

            norm.update({
                "department": sanitize_untrusted_text(str(row["department"]), 150),
                "district": sanitize_untrusted_text(str(row["district"]), 100),
                "office_name": sanitize_untrusted_text(str(row["office_name"]), 150),
                "service_name": sanitize_untrusted_text(str(row["service_name"]), 150),
                "period_label": sanitize_untrusted_text(str(row["period_label"]), 40),
                "breach_rate_score": primary_score if category == "sakala_statistics" else None,
                "digitization_gap_score": primary_score if category == "digitization_coverage" else None,
                "processing_variance_score": variance_val,
                "sample_size": sample_size,
                "office_id": office.office_id if office else None,
                "is_demo_data": source_classification == "SYNTHETIC_DEMONSTRATION",
            })

        elif category == "grievance_records":
            if source_classification == "SYNTHETIC_DEMONSTRATION":
                is_consented = False
            else:
                is_consented = source_classification == "CONSENTED_CITIZEN_DATA"

            subj, r1 = _detect_and_redact_pii(str(row["subject"]))
            gtext, r2 = _detect_and_redact_pii(str(row["grievance_text"]))
            row_pii_redacted = r1 or r2

            svc_id = None
            svc_code = str(row.get("service_code") or "").strip()
            if svc_code:
                svc = svc_by_code.get(svc_code) or svc_by_name.get(svc_code.lower())
                if not svc:
                    errors.append(f"Unknown service_code '{svc_code}'")
                else:
                    svc_id = svc.service_id

            off_code = str(row.get("office_code") or "").strip().upper()
            office = offices_by_code.get(off_code) if off_code else None
            if off_code and not office:
                errors.append(f"Unknown office_code '{off_code}'")

            dedup_key = (subj.lower(), gtext[:120].lower(), str(row["department"]).strip().lower())
            if dedup_key in seen_keys:
                duplicate_count += 1
                errors.append("Duplicate grievance record in batch")
            seen_keys.add(dedup_key)

            norm.update({
                "service_id": svc_id,
                "subject": subj[:255],
                "department": sanitize_untrusted_text(str(row["department"]), 150),
                "complaint_category": sanitize_untrusted_text(str(row.get("complaint_category") or "IMPORTED"), 100),
                "grievance_text": gtext,
                "status": sanitize_untrusted_text(str(row["status"]), 50).upper(),
                "document_language": sanitize_untrusted_text(str(row.get("document_language") or "en"), 60),
                "office_id": office.office_id if office else None,
                "is_anonymized_consented": is_consented,
            })

        elif category == "rti_records":
            subj, r1 = _detect_and_redact_pii(str(row["subject"]))
            body, r2 = _detect_and_redact_pii(str(row["generated_rti"]))
            row_pii_redacted = r1 or r2

            off_code = str(row.get("office_code") or "").strip().upper()
            office = offices_by_code.get(off_code) if off_code else None
            if off_code and not office:
                errors.append(f"Unknown office_code '{off_code}'")

            sub_dt = row.get("submitted_at")
            dl_dt = row.get("response_deadline")
            if sub_dt and not _parse_iso_date(sub_dt):
                errors.append("Invalid submitted_at date")
            if dl_dt and not _parse_iso_date(dl_dt):
                errors.append("Invalid response_deadline date")
            if sub_dt and dl_dt and _parse_iso_date(sub_dt) and _parse_iso_date(dl_dt):
                if _parse_iso_date(dl_dt) < _parse_iso_date(sub_dt):
                    errors.append("Inconsistent dates: response_deadline precedes submitted_at")

            dedup_key = (subj.lower(), body[:120].lower(), str(row["department"]).strip().lower())
            if dedup_key in seen_keys:
                duplicate_count += 1
                errors.append("Duplicate RTI record in batch")
            seen_keys.add(dedup_key)

            norm.update({
                "public_authority": sanitize_untrusted_text(str(row["public_authority"]), 200),
                "department": sanitize_untrusted_text(str(row["department"]), 100),
                "subject": subj[:255],
                "generated_rti": body,
                "status": sanitize_untrusted_text(str(row["status"]), 50).upper(),
                "submitted_at": str(sub_dt).strip() if sub_dt else None,
                "response_deadline": str(dl_dt).strip() if dl_dt else None,
                "document_language": sanitize_untrusted_text(str(row.get("document_language") or "en"), 60),
                "office_id": office.office_id if office else None,
            })

        elif category == "workflow_definitions":
            wcode = sanitize_untrusted_text(str(row["workflow_code"]), 80).upper()
            if wcode in existing_wf_codes or wcode in seen_keys:
                duplicate_count += 1
                errors.append(f"Duplicate workflow_code '{wcode}'")
            seen_keys.add(wcode)

            eff_dt = _parse_iso_date(row["effective_date"])
            if not eff_dt:
                errors.append("Invalid effective_date (expected YYYY-MM-DD)")

            mandatory, ok_m = _parse_json_or_list(row["mandatory_stages"], [])
            optional, ok_o = _parse_json_or_list(row.get("optional_stages"), [])
            transitions, ok_t = _parse_json_or_list(row["permitted_transitions"], {})
            durations, ok_d = _parse_json_or_list(row.get("expected_durations"), {})
            exceptions, ok_e = _parse_json_or_list(row.get("authorized_exceptions"), [])
            cond_st, ok_c = _parse_json_or_list(row.get("conditional_stages"), {})
            par_st, ok_p = _parse_json_or_list(row.get("parallel_stages"), [])
            alt_paths, ok_a = _parse_json_or_list(row.get("alternative_paths"), [])
            rw_loops, ok_r = _parse_json_or_list(row.get("rework_loops"), [])
            app_deps, ok_ap = _parse_json_or_list(row.get("approval_dependencies"), {})
            disc_st, ok_ds = _parse_json_or_list(row.get("discretionary_stages"), [])
            prio_cats, ok_pr = _parse_json_or_list(row.get("priority_categories"), ["NORMAL", "PRIORITY", "EMERGENCY", "STATUTORY_EXEMPT"])
            st_dig, ok_sd = _parse_json_or_list(row.get("stage_digitization"), {})

            if not (ok_m and ok_o and ok_t and ok_d and ok_e and ok_c and ok_p and ok_a and ok_r and ok_ap and ok_ds and ok_pr and ok_sd):
                errors.append("Invalid JSON structure in workflow stage/transition definitions")
            if not isinstance(mandatory, list) or not mandatory:
                errors.append("mandatory_stages must be a non-empty list")
            if not isinstance(transitions, dict):
                errors.append("permitted_transitions must be an object/dictionary")

            svc_id = None
            svc_code = str(row.get("service_code") or "").strip()
            if svc_code:
                svc = svc_by_code.get(svc_code) or svc_by_name.get(svc_code.lower())
                if not svc:
                    errors.append(f"Unknown service_code '{svc_code}'")
                else:
                    svc_id = svc.service_id

            norm.update({
                "workflow_code": wcode,
                "service_id": svc_id,
                "service_name": sanitize_untrusted_text(str(row["service_name"]), 200),
                "workflow_version": sanitize_untrusted_text(str(row.get("workflow_version") or "1.0"), 40),
                "effective_date": eff_dt.isoformat() if eff_dt else "",
                "superseded_date": str(row.get("superseded_date") or "").strip()[:20] or None,
                "mandatory_stages_json": json.dumps(mandatory, ensure_ascii=False),
                "optional_stages_json": json.dumps(optional, ensure_ascii=False),
                "conditional_stages_json": json.dumps(cond_st, ensure_ascii=False),
                "parallel_stages_json": json.dumps(par_st, ensure_ascii=False),
                "alternative_paths_json": json.dumps(alt_paths, ensure_ascii=False),
                "permitted_transitions_json": json.dumps(transitions, ensure_ascii=False),
                "rework_loops_json": json.dumps(rw_loops, ensure_ascii=False),
                "approval_dependencies_json": json.dumps(app_deps, ensure_ascii=False),
                "discretionary_stages_json": json.dumps(disc_st, ensure_ascii=False),
                "expected_durations_json": json.dumps(durations, ensure_ascii=False),
                "working_day_rule": sanitize_untrusted_text(str(row.get("working_day_rule") or "CALENDAR_DAYS"), 40),
                "priority_categories_json": json.dumps(prio_cats, ensure_ascii=False),
                "authorized_exceptions_json": json.dumps(exceptions, ensure_ascii=False),
                "stage_digitization_json": json.dumps(st_dig, ensure_ascii=False),
                "source_reference": sanitize_untrusted_text(str(row.get("source_reference") or ""), 255) or None,
            })

        elif category == "file_movement_events":
            file_ref = sanitize_untrusted_text(str(row["file_ref_pseudo"]), 100)
            wcode = sanitize_untrusted_text(str(row["workflow_code"]), 80).upper()
            stage_id = sanitize_untrusted_text(str(row["stage_id"]), 100)
            ev_ts = _parse_iso_datetime(row["event_timestamp"])
            en_ts = _parse_iso_datetime(row["entry_timestamp"])
            ex_ts = _parse_iso_datetime(row.get("exit_timestamp")) if row.get("exit_timestamp") else None
            assign_ts = _parse_iso_datetime(row.get("assignment_timestamp")) if row.get("assignment_timestamp") else None
            work_ts = _parse_iso_datetime(row.get("work_start_timestamp")) if row.get("work_start_timestamp") else None
            comp_ts = _parse_iso_datetime(row.get("completion_timestamp")) if row.get("completion_timestamp") else None

            if not ev_ts or not en_ts:
                errors.append("Invalid event_timestamp or entry_timestamp (expected ISO timestamp)")
            if row.get("exit_timestamp") and not ex_ts:
                errors.append("Invalid exit_timestamp")
            if en_ts and ex_ts and ex_ts < en_ts:
                errors.append("Inconsistent timestamps: exit_timestamp precedes entry_timestamp")

            ev_type = sanitize_untrusted_text(str(row.get("event_type") or "STAGE_TRANSITION"), 50).upper()
            if ev_type not in {"STAGE_ENTER", "STAGE_ASSIGN", "WORK_START", "STAGE_EXIT", "STAGE_HOLD", "STAGE_REWORK", "STAGE_TRANSFER", "STAGE_COMPLETE", "STAGE_TRANSITION"}:
                errors.append(f"Unsupported event_type '{ev_type}'")

            prio = sanitize_untrusted_text(str(row.get("priority_category") or "NORMAL"), 40).upper()
            if prio not in {"NORMAL", "PRIORITY", "EMERGENCY", "STATUTORY_EXEMPT", "COMPLEX"}:
                errors.append(f"Invalid priority_category '{prio}'")

            wf = wf_by_code.get(wcode)
            if not wf:
                errors.append(f"Unknown workflow_code '{wcode}' (import workflow_definitions first)")

            off_code = str(row.get("office_code") or "").strip().upper()
            office = offices_by_code.get(off_code) if off_code else None
            if off_code and not office:
                errors.append(f"Unknown office_code '{off_code}'")

            exc_ref = sanitize_untrusted_text(str(row.get("exception_ref") or ""), 120) or None
            if wf and not preserve_deviations:
                try:
                    permitted = json.loads(wf.permitted_transitions_json or "{}")
                    auth_exc = set(json.loads(wf.authorized_exceptions_json or "[]"))
                except Exception:
                    permitted, auth_exc = {}, set()
                prev = batch_file_last_stage.get(file_ref)
                if prev and prev[0] == wcode:
                    prev_stage = prev[1]
                    allowed_next = permitted.get(prev_stage, [])
                    if stage_id != prev_stage and allowed_next and stage_id not in allowed_next:
                        if not (exc_ref and exc_ref in auth_exc):
                            errors.append(f"Invalid workflow transition '{prev_stage}' -> '{stage_id}' without authorized exception")

            ev_uid = sanitize_untrusted_text(str(row.get("event_uid") or ""), 100) or None
            if ev_uid:
                uid_key = ("UID", ev_uid)
                if uid_key in seen_keys:
                    duplicate_count += 1
                    errors.append(f"Duplicate event_uid '{ev_uid}'")
                seen_keys.add(uid_key)

            dedup_key = (file_ref, wcode, stage_id, str(row["entry_timestamp"]).strip())
            if dedup_key in existing_wf_events or dedup_key in seen_keys:
                duplicate_count += 1
                errors.append("Duplicate workflow event record")
            seen_keys.add(dedup_key)

            stage_order = None
            if row.get("stage_order") not in (None, ""):
                try:
                    stage_order = int(row["stage_order"])
                    if stage_order < 0:
                        errors.append("Negative stage_order is invalid")
                except (TypeError, ValueError):
                    errors.append("Invalid stage_order")

            if not errors:
                batch_file_last_stage[file_ref] = (wcode, stage_id)

            raw_hold_reason, r1 = _detect_and_redact_pii(str(row.get("hold_reason") or ""))
            raw_rw_reason, r2 = _detect_and_redact_pii(str(row.get("rework_reason") or ""))
            row_pii_redacted = row_pii_redacted or r1 or r2

            norm.update({
                "event_uid": ev_uid,
                "file_ref_pseudo": file_ref,
                "application_ref_pseudo": sanitize_untrusted_text(str(row.get("application_ref_pseudo") or ""), 100) or None,
                "department": sanitize_untrusted_text(str(row.get("department") or ""), 150) or None,
                "service_name": sanitize_untrusted_text(str(row.get("service_name") or ""), 150) or None,
                "workflow_id": wf.workflow_id if wf else None,
                "workflow_code": wcode,
                "workflow_version": sanitize_untrusted_text(str(row.get("workflow_version") or (wf.workflow_version if wf else "1.0")), 40),
                "stage_id": stage_id,
                "stage_name": sanitize_untrusted_text(str(row.get("stage_name") or ""), 150) or None,
                "stage_order": stage_order,
                "event_type": ev_type,
                "event_timestamp": ev_ts.isoformat() if ev_ts else str(row["event_timestamp"]),
                "entry_timestamp": en_ts.isoformat() if en_ts else str(row["entry_timestamp"]),
                "assignment_timestamp": assign_ts.isoformat() if assign_ts else None,
                "work_start_timestamp": work_ts.isoformat() if work_ts else None,
                "completion_timestamp": comp_ts.isoformat() if comp_ts else None,
                "exit_timestamp": ex_ts.isoformat() if ex_ts else None,
                "officer_role": sanitize_untrusted_text(str(row.get("officer_role") or ""), 120) or None,
                "transfer_to_desk": sanitize_untrusted_text(str(row.get("transfer_to_desk") or ""), 120) or None,
                "rework_reason": raw_rw_reason or None,
                "hold_reason": raw_hold_reason or None,
                "hold_type": sanitize_untrusted_text(str(row.get("hold_type") or ""), 60).upper() or None,
                "exception_ref": exc_ref,
                "priority_category": prio,
                "office_id": office.office_id if office else None,
                "office_code": off_code or None,
                "event_provenance": "DATASET_IMPORT",
            })

        if row_pii_redacted:
            pii_redacted_count += 1

        if errors:
            rejected.append({"row_number": idx, "reasons": errors, "raw": {k: neutralize_formula_cell(v) for k, v in row.items()}})
        else:
            accepted.append(norm)

    return {
        "accepted": accepted,
        "rejected": rejected,
        "duplicate_count": duplicate_count,
        "pii_redacted_count": pii_redacted_count,
        "schema_warnings": warnings,
    }


def stage_dataset_import(
    db: Session,
    *,
    category: str,
    source_classification: str,
    dataset_name: str,
    source_reference: str,
    authorization_note: str,
    dataset_version: str,
    file_name: str,
    file_bytes: bytes,
    uploaded_by: int,
    preserve_deviations: bool = False,
) -> DatasetImport:
    """Validate and stage uploaded dataset without committing rows until explicit Admin confirmation."""
    if category not in DATASET_TEMPLATES:
        raise ValueError(f"Unsupported dataset category: {category}")
    if source_classification not in SOURCE_CLASSIFICATIONS:
        raise ValueError(f"Unsupported or unauthorized source classification: {source_classification}")
    if source_classification == "AUTHORIZED_INTERNAL_GOVERNMENT" and not (authorization_note or "").strip():
        raise ValueError("Authorization reference/note is mandatory for AUTHORIZED_INTERNAL_GOVERNMENT datasets.")
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError(f"Uploaded file exceeds maximum size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")

    raw_rows, fmt = _parse_uploaded_rows(file_bytes, file_name)
    validated = _validate_and_normalize_rows(
        db,
        category,
        source_classification,
        raw_rows,
        preserve_deviations=preserve_deviations,
    )
    sha = hashlib.sha256(file_bytes).hexdigest()

    accepted_count = len(validated["accepted"])
    rejected_count = len(validated["rejected"])
    val_status = "VALIDATED" if rejected_count == 0 else ("PARTIAL_VALID" if accepted_count > 0 else "REJECTED")

    record = DatasetImport(
        import_uuid=f"IMP-{uuid.uuid4().hex[:12].upper()}",
        dataset_category=category,
        source_classification=source_classification,
        dataset_name=sanitize_untrusted_text(dataset_name or file_name, 200),
        source_reference=sanitize_untrusted_text(source_reference or "", 300) or None,
        authorization_note=sanitize_untrusted_text(authorization_note or "", 1000) or None,
        file_name=sanitize_untrusted_text(file_name, 200),
        file_format=fmt,
        file_sha256=sha,
        dataset_version=sanitize_untrusted_text(dataset_version or "v1.0", 40),
        uploaded_by=uploaded_by,
        validation_status=val_status,
        total_rows=len(raw_rows),
        accepted_count=accepted_count,
        rejected_count=rejected_count,
        duplicate_count=validated["duplicate_count"],
        pii_redacted_count=validated["pii_redacted_count"],
        import_status="PREVIEW_READY" if accepted_count > 0 else "REJECTED_NO_VALID_ROWS",
        preview_payload_json=json.dumps(
            {"accepted": validated["accepted"], "warnings": validated["schema_warnings"]},
            ensure_ascii=False,
        ),
        rejected_rows_json=json.dumps(validated["rejected"], ensure_ascii=False),
    )
    db.add(record)
    db.add(AuditLog(action=f"DATASET_PREVIEW:{record.import_uuid}:{category}:{source_classification}", user_id=uploaded_by))
    db.commit()
    db.refresh(record)
    return record


def confirm_dataset_import(db: Session, import_id: int, admin_user: User) -> DatasetImport:
    """Commit validated rows inside an atomic transaction with safe rollback on error."""
    record = db.query(DatasetImport).filter(DatasetImport.import_id == import_id).first()
    if not record:
        raise ValueError("Dataset import record not found.")
    if record.import_status == "COMMITTED":
        raise ValueError("Dataset import has already been committed.")
    if record.accepted_count <= 0:
        raise ValueError("Cannot commit import with zero accepted rows.")

    payload = json.loads(record.preview_payload_json or "{}")
    rows: List[Dict[str, Any]] = payload.get("accepted", [])
    if not rows:
        raise ValueError("Staged accepted payload is empty.")

    try:
        with db.begin_nested():
            cat = record.dataset_category
            for row in rows:
                data = dict(row)
                if cat == "government_offices":
                    db.add(Office(**data))
                else:
                    data["import_id"] = record.import_id
                    if cat == "service_transactions":
                        db.add(ServiceTransaction(**data))
                    elif cat in {"sakala_statistics", "digitization_coverage"}:
                        db.add(TransparencyIndicator(**data))
                    elif cat == "grievance_records":
                        data["user_id"] = admin_user.id
                        db.add(Grievance(**data))
                    elif cat == "rti_records":
                        data["user_id"] = admin_user.id
                        db.add(RtiRequest(**data))
                    elif cat == "workflow_definitions":
                        db.add(WorkflowDefinition(**data))
                    elif cat == "file_movement_events":
                        db.add(WorkflowEvent(**data))

            record.import_status = "COMMITTED"
            record.committed_at = datetime.now(timezone.utc)
            db.add(
                AuditLog(
                    action=f"DATASET_IMPORT_COMMIT:{record.import_uuid}:{record.dataset_category}:{len(rows)}_ROWS",
                    user_id=admin_user.id,
                )
            )
        db.commit()
        db.refresh(record)
        from app.services.indicator_pipeline import trigger_safe_recalculation
        trigger_safe_recalculation(
            db,
            trigger_source=f"DATASET_IMPORT_COMMIT:{record.dataset_category}",
            source_classification=record.source_classification,
            triggered_by=admin_user.id,
        )
        if record.dataset_category in {"workflow_definitions", "file_movement_events"} and record.source_classification in {
            "SYNTHETIC_DEMONSTRATION",
            "AUTHORIZED_INTERNAL_GOVERNMENT",
        }:
            try:
                from app.workflow.analytics_engine import run_workflow_intelligence_pipeline
                run_workflow_intelligence_pipeline(
                    db,
                    source_classification=record.source_classification,
                    force=False,
                    triggered_by=admin_user.id,
                )
            except Exception:
                pass
        return record
    except Exception as exc:
        db.rollback()
        record_retry = db.query(DatasetImport).filter(DatasetImport.import_id == import_id).first()
        if record_retry:
            record_retry.import_status = "FAILED_ROLLED_BACK"
            db.add(AuditLog(action=f"DATASET_IMPORT_ROLLBACK:{record_retry.import_uuid}", user_id=admin_user.id))
            db.commit()
        raise RuntimeError(f"Transaction failed and was safely rolled back: {exc}") from exc


def generate_validation_report_csv(record: DatasetImport) -> bytes:
    """Export validation summary and rejected rows CSV with formula-injection protection."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Import UUID", neutralize_formula_cell(record.import_uuid)])
    writer.writerow(["Dataset Name", neutralize_formula_cell(record.dataset_name)])
    writer.writerow(["Category", neutralize_formula_cell(record.dataset_category)])
    writer.writerow(["Source Classification", neutralize_formula_cell(record.source_classification)])
    writer.writerow(["Status", neutralize_formula_cell(record.import_status)])
    writer.writerow(["Total Rows", record.total_rows, "Accepted", record.accepted_count, "Rejected", record.rejected_count])
    writer.writerow([])
    writer.writerow(["Row Number", "Rejection Reasons", "Raw Record JSON"])

    rejected_rows = json.loads(record.rejected_rows_json or "[]")
    for item in rejected_rows:
        writer.writerow([
            item.get("row_number"),
            neutralize_formula_cell("; ".join(item.get("reasons", []))),
            neutralize_formula_cell(json.dumps(item.get("raw", {}), ensure_ascii=False)),
        ])
    return buf.getvalue().encode("utf-8-sig")
