"""Phase 6 ML Dataset Preparation, Consent & Authorization Gate, and Synthetic Corpora."""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.ml.preprocessing import COMPLAINT_TAXONOMY, preprocess_governance_text
from app.models import ConsentRecord, Grievance, Office, RtiRequest, Service

DATA_DIR = Path(__file__).resolve().parent / "data"
SYNTHETIC_COMPLAINTS_PATH = DATA_DIR / "synthetic_complaints_v2.json"
SYNTHETIC_RTI_PATH = DATA_DIR / "synthetic_rti_v2.json"

_OFFICES_DEMO = [
    ("SYN-OFF-01", "Demo Taluk Office Bengaluru North", "Revenue Department"),
    ("SYN-OFF-02", "Demo Taluk Office Bengaluru South", "Revenue Department"),
    ("SYN-OFF-03", "Demo BBMP East Zonal Office", "Municipal Administration"),
    ("SYN-OFF-04", "Demo ULB Municipal Office Mysuru", "Municipal Administration"),
    ("SYN-OFF-05", "Demo Tahsildar Office Mysuru Rural", "Revenue Department"),
    ("SYN-OFF-06", "Demo RTO Central Office Belagavi", "Transport Department"),
    ("SYN-OFF-07", "Demo Food & Civil Supplies Hubballi", "Food & Civil Supplies"),
    ("SYN-OFF-08", "Demo Sub-Registrar Office Shivamogga", "Stamps & Registration"),
]

_SERVICES_DEMO = [
    "Income Certificate",
    "Khata Transfer",
    "Caste Certificate",
    "Building Plan Sanction",
    "Driving License",
    "Ration Card",
    "Encumbrance Certificate",
    "Water Connection",
]

# Non-repetitive, genuinely varied linguistic exemplars per category & language
_CATEGORY_SEEDS: Dict[str, Dict[str, List[Tuple[str, str]]]] = {
    "SERVICE_DELAY": {
        "en": [
            ("sd_en_1", "My {service} application submitted at {office} has exceeded the statutory Sakala limit with zero action for over 35 days."),
            ("sd_en_2", "Even after waiting weeks beyond the due date, {service} processing has not moved forward and delivery remains stalled."),
            ("sd_en_3", "Applied months ago for {service}; deadline lapsed long back and certificate issuance is still pending."),
            ("sd_en_4", "Excessive administrative delay at {office} for {service} even though all initial scrutiny checks finished."),
        ],
        "kn": [
            ("sd_kn_1", "{office} ಕಚೇರಿಯಲ್ಲಿ ಸಲ್ಲಿಸಿದ ನನ್ನ {service} ಅರ್ಜಿ ಸಕಾಲ ಅವಧಿ ಮೀರಿದರೂ ಇನ್ನೂ ವಿಲೇವಾರಿಯಾಗಿಲ್ಲ."),
            ("sd_kn_2", "ಅರ್ಜಿ ಸಲ್ಲಿಸಿ ಒಂದು ತಿಂಗಳು ಕಳೆದರೂ {service} ಪ್ರಮಾಣಪತ್ರ ಇನ್ನೂ ಬಂದಿಲ್ಲ, ಭಾರಿ ವಿಳಂಬವಾಗಿದೆ."),
            ("sd_kn_3", "ನಿಗದಿತ ಗಡುವು ಮುಗಿದು ಅನೇಕ ದಿನಗಳಾದರೂ {service} ಕೆಲಸ ಬಾಕಿ ಉಳಿದಿದೆ."),
        ],
        "kn-latn": [
            ("sd_kl_1", "Nanna {service} arji {office} nalli 40 dina aadaru innu kottilla, sakala deadline mugidide."),
            ("sd_kl_2", "{service} certificate innu bandilla tumba delay aagide dayavittu bega kodi."),
        ],
        "hi": [
            ("sd_hi_1", "{office} में {service} का आवेदन समय सीमा समाप्त होने के बाद भी महीनों से लंबित है।"),
        ],
        "ta": [
            ("sd_ta_1", "{office} அலுவலகத்தில் {service} விண்ணப்பம் காலக்கெடு முடிந்தும் இன்னும் நிலுவையில் உள்ளது."),
        ],
    },
    "REPEATED_OFFICE_VISITS": {
        "en": [
            ("rv_en_1", "I had to visit {office} five separate times in person just to request movement on my {service} file."),
            ("rv_en_2", "Desk staff keep asking me to return next Monday repeatedly without resolving the {service} verification."),
            ("rv_en_3", "Senior citizens are forced to make endless trips to {office} counters every week with no tangible progress."),
        ],
        "kn": [
            ("rv_kn_1", "{service} ಕೆಲಸಕ್ಕಾಗಿ ನಾನು {office} ಕಚೇರಿಗೆ ಐದು ಬಾರಿ ಅಲೆದಾಡಿದರೂ ಅಧಿಕಾರಿಗಳು ಮತ್ತೆ ಬನ್ನಿ ಎನ್ನುತ್ತಿದ್ದಾರೆ."),
            ("rv_kn_2", "ಪ್ರತಿ ವಾರ ಕಚೇರಿಗೆ ಹೋಗಿ ನಿಂತರೂ ನನ್ನ {service} ಅರ್ಜಿಗೆ ಸರಿಯಾದ ಸ್ಪಂದನೆ ಸಿಗುತ್ತಿಲ್ಲ."),
        ],
        "kn-latn": [
            ("rv_kl_1", "Nanna {service} kelasa maadalu {office} kacherige hattu sala hogi bande, bari naale banni antare."),
        ],
        "te": [
            ("rv_te_1", "{service} కోసం {office} కార్యాలయానికి ఐదు సార్లు తిరిగినా పని పూర్తి కాలேదు."),
        ],
    },
    "APPLICATION_STATUS_UNAVAILABLE": {
        "en": [
            ("su_en_1", "When I enter my acknowledgment number on the tracking portal for {service}, the status page stays completely blank."),
            ("su_en_2", "No SMS alert or desk-level tracking stage is shown anywhere; I cannot tell which office holds my {service} file."),
            ("su_en_3", "Status tracker displays 'Record Not Found' even though the receipt was issued at {office} last week."),
        ],
        "kn": [
            ("su_kn_1", "{service} ಅರ್ಜಿಯ ಸ್ವೀಕೃತಿ ಸಂಖ್ಯೆ ಹಾಕಿದರೂ ಆನ್‌ಲೈನ್ ಪೋರ್ಟಲ್‌ನಲ್ಲಿ ಅರ್ಜಿ ಸ್ಥಿತಿ ತೋರಿಸುತ್ತಿಲ್ಲ."),
            ("su_kn_2", "ನನ್ನ ಕಡತ ಯಾವ ಅಧಿಕಾರಿಯ ಬಳಿ ಇದೆ ಎಂಬ ಮಾಹಿತಿ ಎಲ್ಲಿಯೂ ಲಭ್ಯವಿಲ್ಲ."),
        ],
        "kn-latn": [
            ("su_kl_1", "Nanna {service} application status portal nalli kaanistilla blank toristide."),
        ],
        "ur": [
            ("su_ur_1", "{service} کی درخواست کا اسٹیٹس پورٹل پر نظر نہیں آ رہا ہے اور کوئی اپڈیٹ موجود نہیں ہے۔"),
        ],
    },
    "UNEXPLAINED_REJECTION": {
        "en": [
            ("ur_en_1", "My {service} application was summarily rejected by {office} without citing a single missing document or written ground."),
            ("ur_en_2", "Portal suddenly marked the {service} request as 'Dismissed' overnight with an empty remarks field."),
            ("ur_en_3", "Rejected without holding any field inquiry or giving the applicant an opportunity to clarify."),
        ],
        "kn": [
            ("ur_kn_1", "ಯಾವುದೇ ಕಾರಣ ನೀಡದೆ ನನ್ನ {service} ಅರ್ಜಿಯನ್ನು {office} ತಿರಸ್ಕರಿಸಿದೆ, ತಿರಸ್ಕಾರಕ್ಕೆ ಸ್ಪಷ್ಟ ಕಾರಣ ತಿಳಿಸಿಲ್ಲ."),
            ("ur_kn_2", "ಎಲ್ಲಾ ದಾಖಲೆ ಸಲ್ಲಿಸಿದ್ದರೂ ಕಾರಣವಿಲ್ಲದೆ ಅರ್ಜಿ ವಜಾ ಮಾಡಲಾಗಿದೆ."),
        ],
        "kn-latn": [
            ("ur_kl_1", "Yaavude kaarana helade nanna {service} arji reject maadiddare {office} nalli."),
        ],
    },
    "DOCUMENT_VERIFICATION_ISSUE": {
        "en": [
            ("dv_en_1", "Verification clerk demanded notarized affidavits and unlisted legacy revenue extracts not listed in the {service} SOP."),
            ("dv_en_2", "Valid Aadhaar and digital ration records were wrongly marked 'Mismatched Document' during scrutiny at {office}."),
            ("dv_en_3", "Repeated objection raised on already verified supporting annexures without specifying what defect exists."),
        ],
        "kn": [
            ("dv_kn_1", "{service} ಪರಿಶೀಲನೆ ವೇಳೆ ಅನಗತ್ಯ ಹೆಚ್ಚುವರಿ ದಾಖಲೆಗಳನ್ನು ಕೇಳಿ ತೊಂದರೆ ನೀಡಲಾಗುತ್ತಿದೆ."),
            ("dv_kn_2", "ಸರಿಯಾದ ಮೂಲ ದಾಖಲೆಗಳನ್ನು ಕೊಟ್ಟಿದ್ದರೂ ದಾಖಲೆ ಸರಿಯಿಲ್ಲ ಎಂದು ತಡೆ ಹಿಡಿಯಲಾಗಿದೆ."),
        ],
        "kn-latn": [
            ("dv_kl_1", "{service} verification ge list nalli illada extra document keluttiddare."),
        ],
    },
    "TECHNICAL_PORTAL_ISSUE": {
        "en": [
            ("tp_en_1", "Portal throws HTTP 502 server gateway timeout error right when submitting my e-Sign for {service}."),
            ("tp_en_2", "OTP authentication error fails repeatedly and PDF upload button freezes on portal screen for {service}."),
            ("tp_en_3", "Portal session expires during Aadhaar e-KYC OTP upload preventing citizens from submitting {service} online."),
            ("tp_en_4", "Website upload fails with server error 500 whenever attaching scanned PDF documents for {service}."),
            ("tp_en_5", "Online portal server timeout blocks e-Sign OTP login while applying for {service}."),
        ],
        "kn": [
            ("tp_kn_1", "{service} ಅರ್ಜಿ ಸಲ್ಲಿಸುವಾಗ ವೆಬ್‌ಸೈಟ್ ಸರ್ವರ್ ಡೌನ್ ಆಗಿದ್ದು ದಾಖಲೆ ಅಪ್‌ಲೋಡ್ ಆಗುತ್ತಿಲ್ಲ."),
            ("tp_kn_2", "ಓಟಿಪಿ ಬರುತ್ತಿಲ್ಲ ಮತ್ತು ಆನ್‌ಲೈನ್ ಪೋರ್ಟಲ್ ಸರ್ವರ್ ದೋಷ ತೋರಿಸುತ್ತಿದೆ."),
        ],
        "kn-latn": [
            ("tp_kl_1", "Seva Sindhu website server error barutte, PDF upload aaguttilla {service} apply maaduvaaga."),
        ],
    },
    "PROCEDURAL_COMPLEXITY": {
        "en": [
            ("pc_en_1", "Guidelines for {service} give contradictory eligibility steps between the circular PDF and {office} desk."),
            ("pc_en_2", "Applicants are given confusing jurisdiction rules between Tahsildar and Municipal desks for {service}."),
            ("pc_en_3", "Workflow procedure demands five unclear steps without any public checklist explaining rule order for {service}."),
            ("pc_en_4", "Conflicting procedural rules across circulars force citizens into complex multi-desk clearances at {office}."),
            ("pc_en_5", "Unclear eligibility steps and contradictory checklist guidelines confuse applicants for {service}."),
        ],
        "kn": [
            ("pc_kn_1", "{service} ಪಡೆಯಲು ಯಾವ ಕಚೇರಿಯಲ್ಲಿ ಯಾವ ಹಂತ ಅನುಸರಿಸಬೇಕು ಎಂಬ ಸ್ಪಷ್ಟ ನಿಯಮಗಳೇ ತಿಳಿಯುತ್ತಿಲ್ಲ."),
            ("pc_kn_2", "ಪರಸ್ಪರ ವಿರುದ್ಧವಾದ ನಿಯಮಗಳು ಮತ್ತು ಗೊಂದಲದ ಹಂತಗಳಿಂದ {service} ಪ್ರಕ್ರಿಯೆ ಕಠಿಣವಾಗಿದೆ."),
        ],
        "kn-latn": [
            ("pc_kl_1", "{service} procedure tumba confusing aagide, yava step nalli enu rules antha clear illa."),
        ],
    },
    "COMMUNICATION_GAP": {
        "en": [
            ("cg_en_1", "Sent three grievance reminders and emails to {office} regarding {service} but received zero official reply."),
            ("cg_en_2", "Helpline numbers go unanswered all week and inquiry counter staff give no response on {service}."),
            ("cg_en_3", "Citizen emails and follow-up letters to {office} receive no reply or official communication update."),
            ("cg_en_4", "Helpdesk helpline never responds and zero communication notice is sent to applicants waiting on {service}."),
            ("cg_en_5", "No official reply to repeated email reminders and phone inquiries at {office}."),
        ],
        "kn": [
            ("cg_kn_1", "{office} ಸಹಾಯವಾಣಿಗೆ ಹಲವು ಬಾರಿ ಕರೆ ಮಾಡಿದರೂ ಹಾಗೂ ಇಮೇಲ್ ಕಳುಹಿಸಿದರೂ ಯಾವುದೇ ಪ್ರತಿಕ್ರಿಯೆ ಸಿಕ್ಕಿಲ್ಲ."),
            ("cg_kn_2", "ದೂರು ಜ್ಞಾಪನೆ ಕಳುಹಿಸಿದರೂ {office} ಕಚೇರಿಯಿಂದ ಅಧಿಕೃತ ಪ್ರತಿಕ್ರಿಯೆ ಅಥವಾ ಸಂಪರ್ಕ ಮಾಹಿತಿ ಸಿಗುತ್ತಿಲ್ಲ."),
        ],
        "kn-latn": [
            ("cg_kl_1", "{office} helpline phone etthilla, email reply kuda zero aagide {service} bagge."),
        ],
    },
    "SERVICE_ACCESSIBILITY": {
        "en": [
            ("sa_en_1", "The {office} helpdesk lacks Kannada signage, wheelchair ramp access, and assisted kiosk support for elderly citizens."),
            ("sa_en_2", "Rural citizens without high-speed internet cannot access {service} because nearby Grama One center remains closed."),
            ("sa_en_3", "Senior citizens with mobility difficulties face no ramp, disabled access, or Grama One helpdesk for {service}."),
            ("sa_en_4", "No Braille, large-print Kannada assistance, or rural kiosk accessibility at {office} counter."),
            ("sa_en_5", "Elderly and rural applicants lack assisted digital kiosk access for {service} around {office}."),
        ],
        "kn": [
            ("sa_kn_1", "ಹಿರಿಯ ನಾಗರಿಕರು ಮತ್ತು ಗ್ರಾಮೀಣ ಜನರಿಗೆ {service} ಸೇವೆ ಪಡೆಯಲು ಕಚೇರಿಯಲ್ಲಿ ಸರಿಯಾದ ನೆರವು ಹಾಗೂ ರ್ಯಾಂಪ್ ವ್ಯವಸ್ಥೆಯಿಲ್ಲ."),
            ("sa_kn_2", "ಗ್ರಾಮೀಣ ಭಾಗದ ನಾಗರಿಕರಿಗೆ ಗ್ರಾಮ ಒನ್ ಕೇಂದ್ರ ಹಾಗೂ ವಿಕಲಚೇತನರ ಪ್ರವೇಶ ಸೌಲಭ್ಯ ಲಭ್ಯವಿಲ್ಲ."),
        ],
    },
    "MANUAL_PROCESS_DEPENDENCY": {
        "en": [
            ("mp_en_1", "Even after online Seva Sindhu submission, {office} insists on handwritten paper ledger entries and physical folder delivery."),
            ("mp_en_2", "Field inspection reports stay stuck on manual paper registers instead of digital workflow upload for {service}."),
            ("mp_en_3", "Clerks require physical paper printout and manual ledger signatures despite online {service} application."),
            ("mp_en_4", "Manual paper file routing at {office} forces offline folder signatures instead of eOffice workflow."),
            ("mp_en_5", "Offline handwritten register dependency stalls digital processing of {service} at {office}."),
        ],
        "kn": [
            ("mp_kn_1", "ಆನ್‌ಲೈನ್ ಅರ್ಜಿ ಸಲ್ಲಿಸಿದರೂ {office} ಕಚೇರಿಯಲ್ಲಿ ಕೈಬರಹದ ರಿಜಿಸ್ಟರ್ ಮತ್ತು ಕಾಗದದ ಕಡತ ತರಲು ಹೇಳುತ್ತಾರೆ."),
            ("mp_kn_2", "ಡಿಜಿಟಲ್ ಕಡತದ ಬದಲು ಕೈಬರಹದ ಕಾಗದದ ರೆಜಿಸ್ಟರ್‌ನಲ್ಲಿ ದಾಖಲಿಸುವಂತೆ ಕಚೇರಿಯಲ್ಲಿ ಒತ್ತಾಯಿಸುತ್ತಾರೆ."),
        ],
        "ml": [
            ("mp_ml_1", "{service} അപേക്ഷ ഓൺലൈനായി നൽകിയിട്ടും {office} ഓഫീസിൽ പേപ്പർ ഫയൽ നേരിട്ട് നൽകാൻ ആവശ്യപ്പെടുന്നു."),
        ],
    },
    "PAYMENT_OR_FEE_ISSUE": {
        "en": [
            ("pf_en_1", "Government challan fee for {service} was debited twice via UPI but receipt status shows payment pending."),
            ("pf_en_2", "Online fee payment gateway failed after bank deduction and {office} refuses to verify the challan receipt."),
            ("pf_en_3", "Application fee amount deducted from bank account yet challan receipt download fails for {service}."),
            ("pf_en_4", "Duplicate challan fee deduction occurred during {service} payment at {office} without refund."),
            ("pf_en_5", "Challan payment receipt shows unpaid even after successful UPI bank fee transfer for {service}."),
        ],
        "kn": [
            ("pf_kn_1", "{service} ಶುಲ್ಕ ಬ್ಯಾಂಕ್ ಖಾತೆಯಿಂದ ಎರಡು ಬಾರಿ ಕಡಿತಗೊಂಡರೂ ರಶೀದಿ ಪೋರ್ಟಲ್‌ನಲ್ಲಿ ತೋರಿಸುತ್ತಿಲ್ಲ."),
            ("pf_kn_2", "ಆನ್‌ಲೈನ್ ಚಲನ್ ಶುಲ್ಕ ಪಾವತಿಸಿದರೂ ರಶೀದಿ ಸಿಗದೆ {service} ಅರ್ಜಿ ಬಾಕಿ ಉಳಿದಿದೆ."),
        ],
        "mr": [
            ("pf_mr_1", "{service} साठी ऑनलाईन शुल्क भरल्यानंतरही रक्कम प्रलंबित दिसत आहे आणि पावती मिळालेली नाही."),
        ],
    },
    "OTHER_ADMINISTRATIVE_ISSUE": {
        "en": [
            ("oa_en_1", "Citizen feedback requesting drinking water, seating benches, and token display board facilities in {office} waiting hall."),
            ("oa_en_2", "General administrative facility suggestion to extend {office} afternoon counter seating and drinking water hours."),
            ("oa_en_3", "Notice board outside {office} waiting hall needs updated holiday chart and drinking water dispenser."),
            ("oa_en_4", "Public waiting hall seating benches and drinking water shelter canopy need maintenance at {office} premises."),
            ("oa_en_5", "Citizen facility feedback requesting clean restrooms, seating benches, and signage board at {office} waiting hall."),
        ],
        "kn": [
            ("oa_kn_1", "{office} ಕಚೇರಿಯ ನಿರೀಕ್ಷಣಾ ಕೊಠಡಿಯಲ್ಲಿ ಕುಡಿಯುವ ನೀರು ಹಾಗೂ ಆಸನದ ವ್ಯವಸ್ಥೆ ಕಲ್ಪಿಸಲು ವಿನಂತಿ."),
            ("oa_kn_2", "{office} ಕಚೇರಿ ಆವರಣದಲ್ಲಿ ಟೋಕನ್ ಬೋರ್ಡ್ ಹಾಗೂ ನೆರಳಿನ ವ್ಯವಸ್ಥೆ ಸುಧಾರಿಸಲು ಮನವಿ."),
        ],
    },
}

_VARIATION_SUFFIXES = [
    "",
    " Kindly examine the record urgently.",
    " Please clarify next action.",
    " Hoping for prompt resolution.",
    " Tracked under public citizen desk.",
]


def ensure_synthetic_ml_corpora(seed: int = 20261209) -> Tuple[Path, Path]:
    """Generate and persist reproducible separated synthetic ML complaint & RTI datasets."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if SYNTHETIC_COMPLAINTS_PATH.exists() and SYNTHETIC_RTI_PATH.exists():
        return SYNTHETIC_COMPLAINTS_PATH, SYNTHETIC_RTI_PATH

    rng = random.Random(seed)
    complaints_rows: List[Dict[str, Any]] = []
    idx = 0
    # Target ~1,440 varied complaints across 12 categories (120 per category), multi-language, grouped by template family
    for cat in COMPLAINT_TAXONOMY:
        lang_map = _CATEGORY_SEEDS[cat]
        exemplars: List[Tuple[str, str, str]] = []
        for lang_code, items in lang_map.items():
            for fam_id, tmpl in items:
                exemplars.append((lang_code, fam_id, tmpl))

        for k in range(120):
            lang_code, fam_id, tmpl = exemplars[k % len(exemplars)]
            off_code, off_name, dept = _OFFICES_DEMO[(idx + k) % len(_OFFICES_DEMO)]
            svc = _SERVICES_DEMO[(idx * 3 + k) % len(_SERVICES_DEMO)]
            suffix = _VARIATION_SUFFIXES[k % len(_VARIATION_SUFFIXES)] if lang_code == "en" else ""
            raw_txt = tmpl.format(office=off_name, service=svc) + suffix
            prep = preprocess_governance_text(raw_txt)
            period = "2026-Q3" if (k % 3 == 0) else "2026-Q4"
            complaints_rows.append({
                "synthetic_id": f"SYN-ML-CMP-{idx:04d}",
                "category": cat,
                "language": lang_code,
                "template_family": fam_id,
                "office_code": off_code,
                "office_name": off_name,
                "department": dept,
                "service_name": svc,
                "period_label": period,
                "source_classification": "SYNTHETIC_DEMONSTRATION",
                "text": prep["anonymized_text"],
            })
            idx += 1

    SYNTHETIC_COMPLAINTS_PATH.write_text(
        json.dumps(
            {
                "dataset_version": "synthetic_ml_complaints_v1.0",
                "seed": seed,
                "source_classification": "SYNTHETIC_DEMONSTRATION",
                "categories": COMPLAINT_TAXONOMY,
                "records": complaints_rows,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    rti_templates: Dict[str, List[Tuple[str, str]]] = {
        "FILE_STATUS": [
            ("rti_fs_1", "Provide current processing stage and desk-level pendency status of my {service} application at {office}."),
            ("rti_fs_2", "What is the exact queue status and desk stage update for file submitted under {service}?"),
            ("rti_fs_3", "Supply current pendency status and current desk stage of application submitted for {service}."),
            ("rti_fs_kn", "{office} ಕಚೇರಿಯಲ್ಲಿ ಸಲ್ಲಿಸಿದ {service} ಅರ್ಜಿಯ ಪ್ರಸ್ತುತ ಸ್ಥಿತಿ ಮಾಹಿತಿ ನೀಡಿ."),
            ("rti_fs_4", "Provide present status stage and pending desk verification update for {service}."),
        ],
        "PROCESSING_DELAY": [
            ("rti_pd_1", "Explain total processing days elapsed and reasons why {service} exceeded Sakala SLA at {office}."),
            ("rti_pd_2", "Provide delayed application count and overdue delay duration statistics for {service}."),
            ("rti_pd_3", "Explain delay causes for overdue {service} applications exceeding Sakala deadline days."),
            ("rti_pd_kn", "{service} ಸೇವೆಯಲ್ಲಿ ಉಂಟಾದ ವಿಳಂಬದ ಕುರಿತು ವಿವರವಾದ ಮಾಹಿತಿ ನೀಡಿ."),
            ("rti_pd_4", "Supply statistics of delayed cases and Sakala overdue deadline duration at {office}."),
        ],
        "ADMIN_REASONS": [
            ("rti_ar_1", "Supply certified copy of scrutiny sheet and written reasons for rejecting {service} application."),
            ("rti_ar_2", "Provide recorded inspection remarks and written grounds cited for rejecting file at {office}."),
            ("rti_ar_3", "Furnish written reasons and scrutiny remarks explaining dismissal of {service}."),
            ("rti_ar_4", "Provide officer scrutiny remarks and recorded written grounds behind rejection notice."),
        ],
        "FILE_MOVEMENT": [
            ("rti_fm_1", "Furnish complete eOffice file movement register, inward dispatch log, and handling officer designations."),
            ("rti_fm_2", "Supply date-wise file movement dispatch trail showing which desk held file for {service}."),
            ("rti_fm_3", "Provide eOffice file movement dispatch register and desk transition log for {service}."),
            ("rti_fm_4", "Furnish inward and outward dispatch log tracking movement of {service} file across desks."),
        ],
        "PROCEDURE_INFO": [
            ("rti_pi_1", "Provide notified checklist of mandatory documents, fee schedule, and official SOP rules for {service}."),
            ("rti_pi_2", "Supply citizen charter SOP guidelines, fee schedule, and appellate authority circular."),
            ("rti_pi_3", "Furnish official checklist of required documents and notified SOP rules for {service}."),
            ("rti_pi_4", "Provide mandatory document checklist and prescribed fee SOP circular issued for {service}."),
        ],
        "ADMIN_TRANSPARENCY": [
            ("rti_at_1", "Provide Section 4(1)(b) proactive disclosure register and public grievance disposal audit report."),
            ("rti_at_2", "Furnish monthly Sakala compliance disclosure audit report published by {office}."),
            ("rti_at_3", "Supply proactive disclosure Section 4(1)(b) register and transparency audit compliance summary."),
            ("rti_at_4", "Provide public grievance disposal disclosure audit register maintained under RTI Section 4."),
        ],
        "GENERAL_INFO": [
            ("rti_gi_1", "Provide annual office telephone directory, sanctioned staff strength list, and building maintenance budget booklet."),
            ("rti_gi_2", "Supply list of training workshops conducted and stationery procurement budget totals at {office}."),
            ("rti_gi_3", "Furnish annual sanctioned staff roster directory and office maintenance budget booklet."),
            ("rti_gi_4", "Provide office telephone directory, building upkeep budget booklet, and annual workshop roster."),
            ("rti_gi_kn", "{office} ಕಚೇರಿಯ ವಾರ್ಷಿಕ ಸಿಬ್ಬಂದಿ ಪಟ್ಟಿ ಹಾಗೂ ಬಜೆಟ್ ಪುಸ್ತಕದ ಪ್ರತಿ ನೀಡಿ."),
        ],
    }

    rti_rows: List[Dict[str, Any]] = []
    r_idx = 0
    for cat, tmpls in rti_templates.items():
        for rep in range(60):
            fam_id, tmpl = tmpls[rep % len(tmpls)]
            _, off_name, dept = _OFFICES_DEMO[(r_idx + rep) % len(_OFFICES_DEMO)]
            svc = _SERVICES_DEMO[(r_idx + rep * 2) % len(_SERVICES_DEMO)]
            txt = tmpl.format(office=off_name, service=svc)
            rti_rows.append({
                "synthetic_id": f"SYN-ML-RTI-{r_idx:04d}",
                "category": cat,
                "is_transparency_related": cat != "GENERAL_INFO",
                "template_family": fam_id,
                "source_classification": "SYNTHETIC_DEMONSTRATION",
                "text": txt,
            })
            r_idx += 1

    SYNTHETIC_RTI_PATH.write_text(
        json.dumps(
            {
                "dataset_version": "synthetic_ml_rti_v1.0",
                "seed": seed,
                "source_classification": "SYNTHETIC_DEMONSTRATION",
                "records": rti_rows,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return SYNTHETIC_COMPLAINTS_PATH, SYNTHETIC_RTI_PATH


def load_synthetic_ml_complaints(seed: int = 20261209) -> Dict[str, Any]:
    path, _ = ensure_synthetic_ml_corpora(seed=seed)
    return json.loads(path.read_text(encoding="utf-8"))


def load_synthetic_ml_rtis(seed: int = 20261209) -> Dict[str, Any]:
    _, path = ensure_synthetic_ml_corpora(seed=seed)
    return json.loads(path.read_text(encoding="utf-8"))


def prepare_authorized_db_grievances(
    db: Session,
    *,
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
    period_label: Optional[str] = None,
    for_model_training: bool = False,
) -> Dict[str, Any]:
    """
    Prepare privacy-safe, deduplicated grievance records strictly filtered by provenance & consent.
    IMPORTANT: Analytics consent (`MODULE_B_ANONYMIZED_ANALYTICS`) does NOT grant model training consent.
    Training requires `SYNTHETIC_DEMONSTRATION`, authorized government datasets, or explicit `ML_MODEL_TRAINING` consent.
    """
    required_purposes = (
        {"ML_MODEL_TRAINING", "ALL_GOVERNANCE_ANALYTICS"}
        if for_model_training
        else {"MODULE_B_ANONYMIZED_ANALYTICS", "ML_MODEL_TRAINING", "ALL_GOVERNANCE_ANALYTICS"}
    )
    active_user_consents = {
        c.consent_id
        for c in db.query(ConsentRecord)
        .filter(
            ConsentRecord.granted.is_(True),
            ConsentRecord.purpose.in_(list(required_purposes)),
        )
        .all()
    }

    rows = (
        db.query(Grievance)
        .filter(Grievance.source_classification == source_classification)
        .order_by(Grievance.grievance_id.asc())
        .all()
    )
    offices = {o.office_id: o for o in db.query(Office).all()}
    services = {s.service_id: s for s in db.query(Service).all()}

    prepared: List[Dict[str, Any]] = []
    excluded_consent = 0
    excluded_drafts = 0
    excluded_period = 0
    duplicate_count = 0
    seen_hashes: Dict[str, int] = {}

    for g in rows:
        if source_classification == "CONSENTED_CITIZEN_DATA":
            if (g.status or "").strip().lower() == "draft":
                excluded_drafts += 1
                continue
            if not g.is_anonymized_consented or not g.consent_id or g.consent_id not in active_user_consents:
                excluded_consent += 1
                continue

        ts_str = g.submitted_at or (g.created_at.strftime("%Y-%m-%d") if g.created_at else "")
        row_period = "2026-Q4"
        if len(ts_str) >= 7:
            try:
                y = int(ts_str[:4])
                m = int(ts_str[5:7])
                row_period = f"{y}-Q{((m - 1) // 3) + 1}"
            except ValueError:
                pass
        if period_label and len(period_label) == 7 and "-Q" in period_label and row_period != period_label:
            excluded_period += 1
            continue

        raw_txt = f"{g.subject or ''} {g.grievance_text or ''}".strip()
        if not raw_txt:
            continue
        prep = preprocess_governance_text(raw_txt)
        is_dup = prep["dedup_hash"] in seen_hashes
        seen_hashes[prep["dedup_hash"]] = seen_hashes.get(prep["dedup_hash"], 0) + 1
        if is_dup:
            duplicate_count += 1

        off = offices.get(g.office_id)
        svc = services.get(g.service_id)
        prepared.append({
            "grievance_id": g.grievance_id,
            "grievance_ref_pseudo": g.acknowledgment_number or f"GRV-PSEUDO-{g.grievance_id:04d}",
            "office_name": off.office_name if off else (g.department or "General Office"),
            "office_code": g.office_code or (off.office_code if off else None),
            "department": g.department or (off.department_name if off else "General Department"),
            "service_name": svc.service_name.split(" (")[0].strip() if svc else "General Service",
            "period_label": row_period,
            "source_classification": source_classification,
            "anonymized_text": prep["anonymized_text"],
            "model_text": prep["model_text"],
            "language": prep["language"],
            "dedup_hash": prep["dedup_hash"],
            "is_exact_duplicate_text": is_dup,
            "existing_category": g.complaint_category,
        })

    return {
        "source_classification": source_classification,
        "period_label": period_label,
        "eligible_records": prepared,
        "quality_report": {
            "total_scanned": len(rows),
            "eligible_count": len(prepared),
            "excluded_private_drafts": excluded_drafts,
            "excluded_by_consent_policy": excluded_consent,
            "excluded_by_period": excluded_period,
            "duplicate_text_occurrences": duplicate_count,
            "for_model_training": for_model_training,
        },
    }
