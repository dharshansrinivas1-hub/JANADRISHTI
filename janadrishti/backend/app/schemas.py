from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from app.auth.utils import normalize_email, normalize_mobile

COMPROMISED_PASSWORDS = {
    "admin123",
    "officer123",
    "citizen123",
    "pass123",
    "password",
    "password123",
    "password@123",
    "123456",
    "12345678",
    "123456789",
    "1234567890",
    "qwerty",
    "qwerty123",
    "letmein",
    "welcome123",
    "janadrishti",
    "janadrishti123",
    "admin@123",
    "test@123",
    "changeme123",
}


def _validate_strong_password(val: str, email_hint: Optional[str] = None) -> str:
    if not val or len(val) < 8 or len(val) > 256:
        raise ValueError("Password must be between 8 and 256 characters (15+ characters recommended for passphrases).")
    if not val.strip():
        raise ValueError("Password cannot consist solely of whitespace.")
    lowered = val.strip().lower()
    if lowered in COMPROMISED_PASSWORDS:
        raise ValueError("This password is commonly compromised or was a previously exposed default. Choose a unique password or passphrase.")
    if len(set(val)) < 4:
        raise ValueError("Password must use greater character variety.")
    if len(val) < 15:
        if not any(ch.isalpha() for ch in val) or not any(ch.isdigit() for ch in val):
            raise ValueError("Passwords under 15 characters must contain at least one letter and one digit.")
    else:
        classes = sum([
            any(ch.islower() for ch in val),
            any(ch.isupper() for ch in val),
            any(ch.isdigit() for ch in val),
            any((not ch.isalnum() and not ch.isspace()) for ch in val),
        ])
        if classes < 2 and len(val.split()) < 3:
            raise ValueError("Passphrases must contain multiple character classes or at least 3 distinct words.")
    if email_hint:
        norm_email = normalize_email(email_hint)
        local_part = norm_email.split("@")[0] if "@" in norm_email else ""
        if lowered == norm_email or (local_part and len(local_part) >= 4 and lowered == local_part):
            raise ValueError("Password cannot match your email address.")
    return val


# Token Schemas
class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    email: Optional[str] = None
    role: Optional[str] = None


# User Schemas
class UserBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    language_preference: str = "en"
    mobile_number: Optional[str] = Field(default=None, max_length=20)

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if len(cleaned) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return cleaned

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, v: Any) -> str:
        return normalize_email(str(v) if v is not None else "")

    @field_validator("mobile_number", mode="before")
    @classmethod
    def clean_mobile(cls, v: Any) -> Optional[str]:
        return normalize_mobile(v)


class UserCreate(UserBase):
    password: str

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, v: str) -> str:
        return _validate_strong_password(v)

    @model_validator(mode="after")
    def validate_password_against_email(self):
        _validate_strong_password(self.password, email_hint=str(self.email))
        return self


class PasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=256)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def check_new_password_strength(cls, v: str) -> str:
        return _validate_strong_password(v)

    @model_validator(mode="after")
    def ensure_different_password(self):
        if self.new_password == self.current_password:
            raise ValueError("New password must be different from your current password.")
        return self


class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    mobile_number: Optional[str] = Field(default=None, max_length=20)
    language_preference: Optional[str] = None
    role: Optional[str] = None

    @field_validator("name", mode="before")
    @classmethod
    def clean_optional_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) < 2 or len(cleaned) > 100:
            raise ValueError("Name must be between 2 and 100 characters.")
        return cleaned

    @field_validator("email", mode="before")
    @classmethod
    def clean_optional_email(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        return normalize_email(str(v))

    @field_validator("mobile_number", mode="before")
    @classmethod
    def clean_optional_mobile(cls, v: Any) -> Optional[str]:
        return normalize_mobile(v)


class UserResponse(UserBase):
    id: int
    role: str
    file_analytics_authorized: bool = False
    must_change_password: bool = False
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class AdminUserCreate(UserBase):
    password: str
    role: str = "CITIZEN"
    file_analytics_authorized: bool = False
    require_password_change: bool = True

    @field_validator("password")
    @classmethod
    def check_admin_created_password(cls, v: str) -> str:
        return _validate_strong_password(v)

    @field_validator("role")
    @classmethod
    def validate_admin_target_role(cls, v: str) -> str:
        cleaned = (v or "").strip().upper()
        if cleaned not in ("CITIZEN", "OFFICER", "OVERSIGHT_OFFICER", "ADMIN"):
            raise ValueError("Invalid role. Must be CITIZEN, OFFICER, OVERSIGHT_OFFICER, or ADMIN.")
        return cleaned

    @model_validator(mode="after")
    def check_email_overlap(self):
        _validate_strong_password(self.password, email_hint=str(self.email))
        return self


class AdminResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    admin_password: str = Field(..., min_length=1, max_length=256)
    mode: str = Field(default="TEMP_CREDENTIAL")  # TEMP_CREDENTIAL | SINGLE_USE_TOKEN

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        cleaned = (v or "").strip().upper()
        if cleaned not in ("TEMP_CREDENTIAL", "SINGLE_USE_TOKEN"):
            raise ValueError("Reset mode must be TEMP_CREDENTIAL or SINGLE_USE_TOKEN.")
        return cleaned


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, v: Any) -> str:
        return normalize_email(str(v) if v is not None else "")


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def check_reset_password(cls, v: str) -> str:
        return _validate_strong_password(v)


class AdminUserRoleUpdate(BaseModel):
    role: str
    file_analytics_authorized: Optional[bool] = None


# Service Schemas
class ServiceBase(BaseModel):
    service_name: str
    department: str
    sakala_deadline_days: int
    description: Optional[str] = None


class ServiceResponse(ServiceBase):
    service_id: int

    model_config = ConfigDict(from_attributes=True)


# Grievance Assistant Schemas
VALID_GRIEVANCE_STATUSES = {
    "Draft", "Submitted", "Acknowledged", "Under Review",
    "Response Received", "Resolved", "Escalated", "Closed",
    "PENDING", "DELAYED", "RESOLVED", "ESCALATED",
}


class GrievanceCreate(BaseModel):
    service_id: Optional[int] = None
    application_id: Optional[int] = None
    subject: Optional[str] = None
    complaint_category: Optional[str] = None
    department: Optional[str] = None
    recipient_authority: Optional[str] = None
    document_language: str = "English"
    application_number: Optional[str] = None
    grievance_text: str
    generated_complaint: Optional[str] = None
    status: str = "Draft"
    acknowledgment_number: Optional[str] = None
    submitted_at: Optional[str] = None
    escalation_info: Optional[str] = None
    routing_mechanism: Optional[str] = None
    followup_notes: Optional[str] = None
    supporting_doc_refs: Optional[str] = None
    resolution_summary: Optional[str] = None
    is_anonymized_consented: bool = False


class GrievanceUpdate(BaseModel):
    subject: Optional[str] = None
    complaint_category: Optional[str] = None
    department: Optional[str] = None
    recipient_authority: Optional[str] = None
    document_language: Optional[str] = None
    application_number: Optional[str] = None
    application_id: Optional[int] = None
    grievance_text: Optional[str] = None
    generated_complaint: Optional[str] = None
    status: Optional[str] = None
    acknowledgment_number: Optional[str] = None
    submitted_at: Optional[str] = None
    escalation_info: Optional[str] = None
    routing_mechanism: Optional[str] = None
    followup_notes: Optional[str] = None
    supporting_doc_refs: Optional[str] = None
    resolution_summary: Optional[str] = None
    is_anonymized_consented: Optional[bool] = None


class GrievanceResponse(BaseModel):
    grievance_id: int
    user_id: int
    service_id: Optional[int] = None
    application_id: Optional[int] = None
    consent_id: Optional[int] = None
    subject: Optional[str] = None
    complaint_category: Optional[str] = None
    department: Optional[str] = None
    recipient_authority: Optional[str] = None
    document_language: str = "English"
    application_number: Optional[str] = None
    grievance_text: str
    generated_complaint: Optional[str] = None
    status: str
    acknowledgment_number: Optional[str] = None
    submitted_at: Optional[str] = None
    escalation_info: Optional[str] = None
    routing_mechanism: Optional[str] = None
    followup_notes: Optional[str] = None
    supporting_doc_refs: Optional[str] = None
    resolution_summary: Optional[str] = None
    status_history: List[Dict[str, Any]] = Field(default_factory=list)
    revision_history: List[Dict[str, Any]] = Field(default_factory=list)
    is_anonymized_consented: bool = False
    created_at: datetime
    updated_at: Optional[datetime] = None
    service_name: Optional[str] = None
    sakala_deadline_days: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class ComplaintAnalyzeRequest(BaseModel):
    text: str
    language_preference: str = "en"


class ComplaintAnalyzeResponse(BaseModel):
    service_id: Optional[int] = None
    service_name: Optional[str] = None
    department: Optional[str] = None
    sakala_deadline_days: Optional[int] = None
    entitlement: Optional[str] = None
    suggested_action: str  # SAKALA_APPEAL, IPGRS, RTI, LOKAYUKTA
    action_reason: str
    suggested_title: str


class LetterGenerateRequest(BaseModel):
    text: str
    service_id: Optional[int] = None
    language_preference: str = "en"
    action_type: str  # SAKALA_APPEAL, IPGRS, RTI, LOKAYUKTA
    citizen_details: Dict[str, str]  # name, phone, address


class LetterGenerateResponse(BaseModel):
    generated_letter: str


# RTI Schemas
class RtiCreate(BaseModel):
    applicant_name: Optional[str] = None
    public_authority: Optional[str] = None
    pio_details: Optional[str] = None
    subject: Optional[str] = None
    information_items: Optional[List[str]] = None
    time_period: Optional[str] = None
    file_reference_number: Optional[str] = None
    application_id: Optional[int] = None
    delivery_mode: str = "Electronic / Portal & Email"
    document_language: str = "English"
    generated_rti: str
    department: str
    is_first_appeal: bool = False
    status: str = "Draft"


class RtiUpdate(BaseModel):
    generated_rti: Optional[str] = None
    status: Optional[str] = None
    subject: Optional[str] = None
    acknowledgment_number: Optional[str] = None
    submitted_at: Optional[str] = None
    response_deadline: Optional[str] = None
    response_received: Optional[str] = None
    response_received_at: Optional[str] = None
    partial_response_notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    appeal_info: Optional[str] = None
    is_first_appeal: Optional[bool] = None
    application_id: Optional[int] = None


class RtiResponse(BaseModel):
    rti_id: int
    user_id: int
    applicant_name: Optional[str] = None
    public_authority: Optional[str] = None
    pio_details: Optional[str] = None
    subject: Optional[str] = None
    information_items: List[str] = Field(default_factory=list)
    time_period: Optional[str] = None
    file_reference_number: Optional[str] = None
    application_id: Optional[int] = None
    delivery_mode: Optional[str] = None
    document_language: Optional[str] = "English"
    generated_rti: str
    department: str
    status: str
    acknowledgment_number: Optional[str] = None
    submitted_at: Optional[str] = None
    response_deadline: Optional[str] = None
    response_received: Optional[str] = None
    response_received_at: Optional[str] = None
    partial_response_notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    appeal_info: Optional[str] = None
    is_first_appeal: bool = False
    deadline_rule_verified: bool = False
    status_history: List[Dict[str, Any]] = Field(default_factory=list)
    revision_history: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# Department, Service, Translation & Data Source Admin Schemas
class DepartmentCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=150)
    name_kn: Optional[str] = None
    head_designation: Optional[str] = None
    official_portal_url: Optional[str] = None
    description: Optional[str] = None


class DepartmentResponse(DepartmentCreate):
    dept_id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class AdminServiceCreate(BaseModel):
    service_name: str = Field(..., min_length=2, max_length=255)
    department: str = Field(..., min_length=2, max_length=100)
    sakala_deadline_days: int = Field(..., ge=1, le=365)
    description: Optional[str] = None


class TranslationSettingUpdate(BaseModel):
    enabled: Optional[bool] = None
    custom_overrides: Optional[Dict[str, Any]] = None

    @field_validator("custom_overrides")
    @classmethod
    def check_overrides(cls, v: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if v is None:
            return None
        from app.services.translation_manager import sanitize_override_tree
        return sanitize_override_tree(v)


class DataSourceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    source_type: str = "demonstration_seed"
    department: Optional[str] = None
    url_or_path: Optional[str] = None
    verification_status: str = "VERIFIED"
    is_active: bool = True
    record_count: int = 0
    description: Optional[str] = None


class DataSourceUpdate(BaseModel):
    verification_status: Optional[str] = None
    is_active: Optional[bool] = None
    record_count: Optional[int] = None
    description: Optional[str] = None


# Dedicated Citizen Tools Schemas (Sakala Checker, Multilingual Generator, App Tracker)
class SakalaCheckRequest(BaseModel):
    service_code: Optional[str] = None
    service_name: Optional[str] = None
    submission_date: Optional[str] = None
    actual_completion_date: Optional[str] = None
    acknowledgment_number: Optional[str] = None
    is_completed: bool = False
    region: Optional[str] = "Karnataka"
    day_basis_override: Optional[str] = None
    verified_extension_days: int = 0
    extension_reference: Optional[str] = None


class MultilingualComplaintRequest(BaseModel):
    citizen_name: Optional[str] = ""
    department: Optional[str] = ""
    service_name: Optional[str] = ""
    complaint_category: Optional[str] = "service_delay"
    subject: Optional[str] = ""
    problem_description: str = Field(..., min_length=3, max_length=3500)
    acknowledgment_number: Optional[str] = ""
    application_date: Optional[str] = ""
    previous_communication: Optional[str] = ""
    desired_resolution: Optional[str] = ""
    recipient_authority: Optional[str] = ""
    preferred_language: str = "English"


class MultilingualRtiRequest(BaseModel):
    applicant_name: Optional[str] = ""
    public_authority: str = Field(..., min_length=2, max_length=200)
    department: str = Field(..., min_length=2, max_length=200)
    pio_details: Optional[str] = ""
    subject: str = Field(..., min_length=2, max_length=250)
    information_items: List[str] = Field(..., min_length=1)
    time_period: Optional[str] = ""
    file_reference_number: Optional[str] = ""
    delivery_mode: str = "Electronic / Portal & Email"
    preferred_language: str = "English"
    is_first_appeal: bool = False
    original_rti_ref: Optional[str] = ""
    original_submission_date: Optional[str] = ""


class DocumentTranslateRequest(BaseModel):
    text: str = Field(..., min_length=5, max_length=6000)
    target_language: str = Field(..., min_length=2, max_length=80)
    doc_type: str = "complaint"


class DocumentExportRequest(BaseModel):
    title: str = "Janadrishti Document"
    content: str = Field(..., min_length=1, max_length=20000)
    language: str = "English"
    format: str = "pdf"  # pdf, docx, txt


class ServiceApplicationCreate(BaseModel):
    service_id: Optional[int] = None
    application_number: str = Field(..., min_length=2, max_length=100)
    gsc_number: Optional[str] = None
    department: str = Field(..., min_length=2, max_length=150)
    service_name: str = Field(..., min_length=2, max_length=200)
    office_name: Optional[str] = None
    submission_date: str
    expected_completion_date: Optional[str] = None
    actual_completion_date: Optional[str] = None
    recorded_status: str = "Submitted"
    status_verification_source: str = "CITIZEN_REPORTED"
    official_tracking_url: Optional[str] = "https://sakala.kar.nic.in/"
    notes: Optional[str] = None


class ServiceApplicationUpdate(BaseModel):
    recorded_status: Optional[str] = None
    gsc_number: Optional[str] = None
    office_name: Optional[str] = None
    expected_completion_date: Optional[str] = None
    actual_completion_date: Optional[str] = None
    related_grievance_id: Optional[int] = None
    related_rti_id: Optional[int] = None
    notes: Optional[str] = None
    timeline_event: Optional[str] = None


class ServiceApplicationResponse(BaseModel):
    application_id: int
    user_id: int
    service_id: Optional[int] = None
    application_number: str
    gsc_number: Optional[str] = None
    department: str
    service_name: str
    office_name: Optional[str] = None
    submission_date: str
    expected_completion_date: Optional[str] = None
    actual_completion_date: Optional[str] = None
    recorded_status: str
    derived_deadline_status: Optional[str] = None
    overdue_days: Optional[int] = None
    status_verification_source: str
    official_tracking_url: Optional[str] = None
    related_grievance_id: Optional[int] = None
    related_rti_id: Optional[int] = None
    deadline_basis: Optional[str] = None
    notes: Optional[str] = None
    timeline: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: Optional[datetime] = None


class TransparencyCalculateRequest(BaseModel):
    weights: Optional[Dict[str, float]] = None
    thresholds: Optional[Dict[str, float]] = None
    period: str = "2026-Q4"
    source_classification: Optional[str] = None
    department: Optional[str] = None
    district: Optional[str] = None
    office: Optional[str] = None
    service: Optional[str] = None
    min_sample_override: Optional[int] = None
    persist_snapshot: bool = False


class TransparencyRecalculateRequest(BaseModel):
    period_label: str = "2026-Q4"
    source_classification: str = "SYNTHETIC_DEMONSTRATION"
    force: bool = False


class TransparencyScoringConfigUpdate(BaseModel):
    weights: Optional[Dict[str, float]] = None
    normalization_profile: Optional[Dict[str, Dict[str, Any]]] = None
    risk_thresholds: Optional[Dict[str, float]] = None
    min_evidence_coverage_pct: float = 55.0
    min_sample_size: int = 30
    partial_digital_weight: float = 0.5
    config_note: Optional[str] = None


# Transparency Index Schemas
class TransparencyIndexResponse(BaseModel):
    index_id: int
    office_name: str
    service_name: str
    breach_rate: float
    complaint_density: float
    digitization_gap: float
    risk_score: float
    data_source: str = "demonstration_seed"

    model_config = ConfigDict(from_attributes=True)


class TransparencyExplainResponse(BaseModel):
    summary_en: str
    summary_kn: str
    top_risk_offices: List[Dict[str, Any]]
    methodology: str
    data_source_label: str


# File Movement Analytics (Module C)
class FileStageStep(BaseModel):
    stage: str
    officer_role: str
    dwell_days: int
    expected_days: int
    is_discretionary: bool = False
    status: str


class FileAnalyticsRecordResponse(BaseModel):
    record_id: int
    application_number: str
    service_name: str
    department: str
    district: str
    office_name: str
    current_stage: str
    stages: List[Dict[str, Any]]
    elapsed_days: int
    sla_days: int
    status: str
    anomaly_type: Optional[str] = None
    is_demo_data: bool = True


# Natural Language Query Schemas
class NLQueryRequest(BaseModel):
    query: str


class NLQueryResponse(BaseModel):
    answer_en: str
    answer_kn: str
    results: List[Dict[str, Any]]
    data_source_label: str = "Demonstration Dataset"


# Audit Logs
class AuditLogResponse(BaseModel):
    log_id: int
    action: str
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


# Government Website Registry Schemas
class WebsiteBase(BaseModel):
    slug: str = Field(..., min_length=2, max_length=100)
    website_name: str = Field(..., min_length=2, max_length=200)
    verified_url: str = Field(..., min_length=8, max_length=500)
    alternative_names: List[str] = Field(default_factory=list)
    kannada_names: List[str] = Field(default_factory=list)
    search_keywords: List[str] = Field(default_factory=list)
    department: str
    description: str
    available_services: List[str] = Field(default_factory=list)
    verification_date: str
    verification_status: str = "VERIFIED_ACTIVE"
    source: str
    is_official: bool = True


class WebsiteCreate(WebsiteBase):
    pass


class WebsiteUpdate(BaseModel):
    website_name: Optional[str] = None
    verified_url: Optional[str] = None
    alternative_names: Optional[List[str]] = None
    kannada_names: Optional[List[str]] = None
    search_keywords: Optional[List[str]] = None
    department: Optional[str] = None
    description: Optional[str] = None
    available_services: Optional[List[str]] = None
    verification_date: Optional[str] = None
    verification_status: Optional[str] = None
    source: Optional[str] = None
    is_official: Optional[bool] = None


class WebsiteResponse(WebsiteBase):
    id: int
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# AI Assistant & Conversation Schemas
class AssistantSource(BaseModel):
    title: str
    url: Optional[str] = None
    snippet: Optional[str] = None
    source_type: str = "official_registry"  # official_registry, sakala_rag, verified_rag_document, live_web_search, unverified_web
    is_official: bool = False
    date: Optional[str] = None
    source_id: Optional[str] = None
    cite_label: Optional[str] = None
    issuing_authority: Optional[str] = None
    section_or_clause: Optional[str] = None
    page_number: Optional[str] = None
    effective_date: Optional[str] = None
    excerpt: Optional[str] = None
    original_language: Optional[str] = None
    verification_status: Optional[str] = None


class AssistantAction(BaseModel):
    type: str  # open_external_url, navigate_internal, generate_grievance, generate_rti, check_sakala_deadline, show_documents, track_application, prompt_clarification
    label: str
    url: Optional[str] = None
    route: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
    requires_confirmation: bool = False
    is_official: Optional[bool] = None
    verification_status: Optional[str] = None


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[str] = None
    language_preference: Optional[str] = None  # UI language code (kn, en, ta, hi, etc.)
    ai_language: Optional[str] = None  # Explicit independent AI conversation language override
    use_web_search: bool = True
    citizen_details: Optional[Dict[str, str]] = None


class AssistantChatResponse(BaseModel):
    conversation_id: str
    message: str
    intent: str
    language: str
    sources: List[AssistantSource] = Field(default_factory=list)
    actions: List[AssistantAction] = Field(default_factory=list)
    suggested_followups: List[str] = Field(default_factory=list)
    service_analysis: Optional[Dict[str, Any]] = None
    generated_draft: Optional[Dict[str, Any]] = None
    matched_websites: List[Dict[str, Any]] = Field(default_factory=list)
    web_search_used: bool = False
    web_search_status: str = "not_needed"
    ai_provider: str = "grounded_fallback"
    disclaimer: Optional[str] = None
    evidence_status: Optional[str] = None
    evidence_limitations: Optional[str] = None
    conflicting_sources: bool = False
    routing_recommendation: Optional[Dict[str, Any]] = None


class ConversationCreate(BaseModel):
    title: Optional[str] = "New Conversation"
    language: str = "en"


class ConversationUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)


class ConversationMessageResponse(BaseModel):
    message_id: int
    conversation_id: str
    role: str
    content: str
    intent: Optional[str] = None
    language: str
    sources: List[Dict[str, Any]] = Field(default_factory=list)
    actions: List[Dict[str, Any]] = Field(default_factory=list)
    suggested_followups: List[str] = Field(default_factory=list)
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime


class ConversationSummaryResponse(BaseModel):
    conversation_id: str
    title: str
    language: str
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(BaseModel):
    conversation_id: str
    title: str
    language: str
    created_at: datetime
    updated_at: datetime
    messages: List[ConversationMessageResponse] = Field(default_factory=list)


# Oversight Portal: Governance Analytics Assistant & Privacy-Safe Monitoring Schemas
class AdminAssistantRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    language: str = "en"
    session_id: Optional[str] = None
    reset_filters: bool = False
    filters: Optional[Dict[str, Any]] = None


class AdminAssistantResponse(BaseModel):
    assistant_name: str = "Governance Analytics Assistant"
    title: str = "Governance Analytics Report"
    answer: str
    analysis_type: str = "Governance Analytics Report"
    data_source_label: str = "Source: Governance Analytics Dataset"
    record_count: int = 0
    statistics: List[Dict[str, Any]] = Field(default_factory=list)
    records: List[Dict[str, Any]] = Field(default_factory=list)
    limitations: Optional[str] = None
    recommendations: List[str] = Field(default_factory=list)
    metrics_summary: Optional[Dict[str, Any]] = None
    suggested_queries: List[str] = Field(default_factory=list)
    access_notice: Optional[str] = None
    session_id: Optional[str] = None
    active_filters: Optional[Dict[str, Any]] = None
    evidence_objects: List[Dict[str, Any]] = Field(default_factory=list)
    evidence_coverage: Optional[Dict[str, Any]] = None
    rag_citations: List[Dict[str, Any]] = Field(default_factory=list)
    query_plan_summary: Optional[Dict[str, Any]] = None
    validation_status: Optional[Dict[str, Any]] = None
    prioritized_recommendations: List[Dict[str, Any]] = Field(default_factory=list)


class KnowledgeBaseRuleCreate(BaseModel):
    service_code: str
    service_name: str
    service_name_kn: Optional[str] = ""
    department: str
    sla_days: int
    statutory_act: str = "Karnataka Sakala Services Act, 2011"
    designated_officer: str = "Designated Officer"
    first_appellate: str = "First Appellate Authority"
    procedure: str
    official_portal_url: str = "https://sevasindhu.karnataka.gov.in/"


# Phase 2: Offices, Authorized Dataset Imports & Consent Records Schemas
class OfficeResponse(BaseModel):
    office_id: int
    office_code: str
    office_name: str
    department_id: Optional[int] = None
    department_name: str
    district: str
    jurisdiction: Optional[str] = None
    office_type: Optional[str] = None
    is_active: bool = True
    source_classification: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DatasetImportSummary(BaseModel):
    import_id: int
    import_uuid: str
    dataset_category: str
    source_classification: str
    dataset_name: str
    source_reference: Optional[str] = None
    authorization_note: Optional[str] = None
    file_name: str
    file_format: str
    file_sha256: str
    dataset_version: str
    uploaded_by: Optional[int] = None
    validation_status: str
    total_rows: int
    accepted_count: int
    rejected_count: int
    duplicate_count: int
    pii_redacted_count: int
    import_status: str
    created_at: datetime
    committed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class DatasetPreviewResponse(DatasetImportSummary):
    preview_rows: List[Dict[str, Any]] = Field(default_factory=list)
    rejected_rows: List[Dict[str, Any]] = Field(default_factory=list)
    schema_warnings: List[str] = Field(default_factory=list)


class ConsentCreateRequest(BaseModel):
    purpose: str = Field(..., min_length=3, max_length=120)
    consent_version: str = Field(default="v1.0", max_length=30)
    granted: bool = True
    processing_permissions: Dict[str, Any] = Field(default_factory=dict)


class ConsentRecordResponse(BaseModel):
    consent_id: int
    user_id: int
    purpose: str
    consent_version: str
    granted: bool
    processing_permissions: Dict[str, Any] = Field(default_factory=dict)
    granted_at: Optional[datetime] = None
    withdrawn_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# Phase 3: Verified Government Knowledge Base & Hybrid RAG Schemas
class KnowledgeDocumentResponse(BaseModel):
    doc_id: int
    doc_code: str
    title: str
    issuing_authority: str
    official_source_url: Optional[str] = None
    document_category: str
    department: Optional[str] = None
    service_name: Optional[str] = None
    document_version: str
    publication_date: Optional[str] = None
    effective_date: Optional[str] = None
    expiry_or_superseded_date: Optional[str] = None
    superseded_by_doc_id: Optional[int] = None
    verification_status: str
    document_hash: str
    language: str
    source_classification: str
    ocr_used: bool = False
    ocr_quality_status: str = "NOT_NEEDED"
    ingestion_error: Optional[str] = None
    chunk_count: int = 0
    embedding_model: Optional[str] = None
    embedding_status: str = "PENDING"
    ingested_at: datetime

    model_config = ConfigDict(from_attributes=True)


class KnowledgeWebImportRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=500)
    title: Optional[str] = Field(default=None, max_length=255)
    issuing_authority: str = Field(default="Government of Karnataka", min_length=2, max_length=200)
    document_category: str = "portal_guide"
    department: Optional[str] = None
    service_name: Optional[str] = None
    effective_date: Optional[str] = None
    allow_unofficial: bool = False


class KnowledgeStatusUpdateRequest(BaseModel):
    verification_status: str
    superseded_by_doc_id: Optional[int] = None
    expiry_date: Optional[str] = None
    rejection_note: Optional[str] = None


class KnowledgeSearchTestRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    mode: str = Field(default="hybrid", pattern="^(hybrid|keyword|semantic)$")
    top_k: int = Field(default=5, ge=1, le=20)
    department: Optional[str] = None
    service_name: Optional[str] = None
    language: Optional[str] = None
    reference_date: Optional[str] = None
    include_unverified: bool = False


# Phase 4: Holiday Calendar, Intelligent Routing & Citizen Reminders Schemas
class HolidayCalendarItemInput(BaseModel):
    holiday_date: str
    holiday_name: str = Field(..., min_length=2, max_length=200)
    state_or_region: str = "Karnataka"
    holiday_classification: str = "PUBLIC_GAZETTED"
    official_notification_ref: Optional[str] = None
    effective_date: Optional[str] = None
    source_doc_id: Optional[int] = None
    source_title: Optional[str] = None


class HolidayCalendarImportRequest(BaseModel):
    items: List[HolidayCalendarItemInput] = Field(..., min_length=1)


class HolidayStatusUpdateRequest(BaseModel):
    verification_status: str  # VERIFIED, REJECTED, ARCHIVED
    official_notification_ref: Optional[str] = None


class HolidayCalendarResponse(BaseModel):
    holiday_id: int
    holiday_date: str
    holiday_name: str
    applicable_year: int
    state_or_region: str
    holiday_classification: str
    official_notification_ref: Optional[str] = None
    verification_status: str
    effective_date: Optional[str] = None
    source_doc_id: Optional[int] = None
    source_title: Optional[str] = None
    last_verified_date: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GrievanceRouteRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=3000)
    service_code: Optional[str] = None
    service_name: Optional[str] = None
    submission_date: Optional[str] = None
    actual_completion_date: Optional[str] = None
    region: Optional[str] = "Karnataka"


class CitizenReminderCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    message: str = Field(..., min_length=2, max_length=1000)
    due_date: Optional[str] = None
    reminder_type: str = "CITIZEN_CUSTOM"
    related_entity_type: Optional[str] = "custom"
    related_entity_id: Optional[int] = None


# ---------------------------------------------------------------------------
# AI-Powered Translation Management Schemas
# ---------------------------------------------------------------------------
_UNSAFE_KEY_SEGMENTS = {"__proto__", "constructor", "prototype"}


def _validate_safe_lang_code(value: str) -> str:
    cleaned = (value or "").strip().lower()
    if not cleaned or len(cleaned) > 12 or not cleaned.isalpha():
        raise ValueError("Invalid language code.")
    return cleaned


def _validate_safe_translation_key(value: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned or len(cleaned) > 160:
        raise ValueError("Translation key must be between 1 and 160 characters.")
    if any(ch.isspace() for ch in cleaned):
        raise ValueError("Translation key must not contain whitespace.")
    segments = cleaned.split(".")
    for seg in segments:
        if not seg or seg.lower() in _UNSAFE_KEY_SEGMENTS:
            raise ValueError("Translation key contains a prohibited or empty segment.")
        if not all(ch.isalnum() or ch in ("_", "-") for ch in seg):
            raise ValueError("Translation key segments may only contain letters, numbers, '_', or '-'.")
    return cleaned


def _validate_safe_translation_value(value: str) -> str:
    if value is None:
        raise ValueError("Translation value cannot be null.")
    text = str(value)
    if len(text) > 4000:
        raise ValueError("Translation value exceeds maximum length (4000 chars).")
    lowered = text.lower()
    if "<script" in lowered or "</script" in lowered or "javascript:" in lowered:
        raise ValueError("HTML script payloads are not allowed in UI translations.")
    return text


class TranslationAITranslateRequest(BaseModel):
    lang_code: str = Field(..., min_length=2, max_length=12)
    translation_key: str = Field(..., min_length=1, max_length=160)
    mode: str = Field(default="translate")  # translate | improve
    save_as_pending: bool = True

    @field_validator("lang_code")
    @classmethod
    def check_lang(cls, v: str) -> str:
        return _validate_safe_lang_code(v)

    @field_validator("translation_key")
    @classmethod
    def check_key(cls, v: str) -> str:
        return _validate_safe_translation_key(v)

    @field_validator("mode")
    @classmethod
    def check_mode(cls, v: str) -> str:
        val = (v or "translate").strip().lower()
        if val not in ("translate", "improve"):
            raise ValueError("Mode must be 'translate' or 'improve'.")
        return val


class TranslationApproveRequest(BaseModel):
    lang_code: str = Field(..., min_length=2, max_length=12)
    translation_key: str = Field(..., min_length=1, max_length=160)
    updated_value: str = Field(..., min_length=1, max_length=4000)
    source: str = Field(default="ai_gemini")
    revision_id: Optional[int] = None

    @field_validator("lang_code")
    @classmethod
    def check_lang(cls, v: str) -> str:
        return _validate_safe_lang_code(v)

    @field_validator("translation_key")
    @classmethod
    def check_key(cls, v: str) -> str:
        return _validate_safe_translation_key(v)

    @field_validator("updated_value")
    @classmethod
    def check_val(cls, v: str) -> str:
        cleaned = _validate_safe_translation_value(v)
        if not cleaned.strip():
            raise ValueError("Approved translation value cannot be blank.")
        return cleaned

    @field_validator("source")
    @classmethod
    def check_source(cls, v: str) -> str:
        val = (v or "ai_gemini").strip().lower()
        if val not in ("manual", "ai_gemini", "ai_bulk", "rollback"):
            raise ValueError("Invalid translation source.")
        return val


class TranslationRejectRequest(BaseModel):
    lang_code: str = Field(..., min_length=2, max_length=12)
    translation_key: str = Field(..., min_length=1, max_length=160)
    revision_id: Optional[int] = None
    reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("lang_code")
    @classmethod
    def check_lang(cls, v: str) -> str:
        return _validate_safe_lang_code(v)

    @field_validator("translation_key")
    @classmethod
    def check_key(cls, v: str) -> str:
        return _validate_safe_translation_key(v)


class TranslationBulkJobCreateRequest(BaseModel):
    mode: str = Field(..., description="selected_keys | missing_keys | full_pack | improve_existing | new_keys_all_languages")
    lang_codes: List[str] = Field(default_factory=list, max_length=30)
    keys: List[str] = Field(default_factory=list, max_length=500)
    batch_size: int = Field(default=8, ge=1, le=25)
    overwrite_approved: bool = False
    run_async: bool = False

    @field_validator("mode")
    @classmethod
    def check_mode(cls, v: str) -> str:
        allowed = {"selected_keys", "missing_keys", "full_pack", "improve_existing", "new_keys_all_languages"}
        val = (v or "").strip().lower()
        if val not in allowed:
            raise ValueError(f"Bulk translation mode must be one of: {', '.join(sorted(allowed))}")
        return val

    @field_validator("lang_codes")
    @classmethod
    def check_langs(cls, v: List[str]) -> List[str]:
        return [_validate_safe_lang_code(item) for item in (v or [])]

    @field_validator("keys")
    @classmethod
    def check_keys(cls, v: List[str]) -> List[str]:
        return [_validate_safe_translation_key(item) for item in (v or [])]


class TranslationRollbackRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)




