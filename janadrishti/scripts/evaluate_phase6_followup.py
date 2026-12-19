"""Phase 6 Evaluation Follow-Up Audit & Separately Authored Multilingual Challenge Set Benchmark."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from sklearn.metrics import accuracy_score, f1_score
from sklearn.pipeline import Pipeline
from sklearn.calibration import CalibratedClassifierCV
from sklearn.svm import LinearSVC

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ml.classifiers import _group_stratified_split
from app.ml.datasets import load_synthetic_ml_complaints
from app.ml.features import build_tfidf_vectorizer
from app.ml.preprocessing import COMPLAINT_TAXONOMY, preprocess_governance_text

EVAL_DIR = BACKEND_DIR / "app" / "ml" / "evaluation"
CHALLENGE_PATH = BACKEND_DIR / "app" / "ml" / "data" / "challenge_complaints_eval.json"

# Separately authored 36-item unseen, noisy, mixed-language / Kanglish / ambiguous challenge corpus
_CHALLENGE_ITEMS = [
    ("SERVICE_DELAY", "en", "Months have gone by after filing for birth record endorsement and zero file progression happened past clerk desk."),
    ("SERVICE_DELAY", "kn", "ನನ್ನ ಕುಟುಂಬ ಪಡಿತರ ಚೀಟಿ ತಿದ್ದುಪಡಿ ಕೆಲಸ ಎರಡು ತಿಂಗಳಾದರೂ ಮುಗಿದೇ ಇಲ್ಲ."),
    ("SERVICE_DELAY", "kn-latn", "2 months ayitu caste card apply madi innu kai ge siglilla sakala date kuda datide."),
    ("REPEATED_OFFICE_VISITS", "en", "Each Friday I commute 25 km to taluk building only to hear the dealing hand is out on field tour."),
    ("REPEATED_OFFICE_VISITS", "kn", "ವಾರಕ್ಕೆ ಎರಡು ಸಲ ತಾಲ್ಲೂಕು ಕಚೇರಿಗೆ ಬಂದು ಕಾದರೂ ಕಡತ ಮುಂದಕ್ಕೆ ಹೋಗುತ್ತಿಲ್ಲ."),
    ("REPEATED_OFFICE_VISITS", "kn-latn", "Nalku baari kacherige bandu hodaru innond dina banni antha tirugisuttiddare."),
    ("APPLICATION_STATUS_UNAVAILABLE", "en", "Receipt reference shows invalid JSON screen whenever tracking progress online and helpdesk lacks desk code."),
    ("APPLICATION_STATUS_UNAVAILABLE", "kn", "ಅರ್ಜಿ ಸಂಖ್ಯೆ ಹಾಕಿದರೆ ವೆಬ್‌ನಲ್ಲಿ ಏನೂ ಮಾಹಿತಿ ಬರುತ್ತಿಲ್ಲ, ಫೈಲ್ ಎಲ್ಲಿದೆ ಗೊತ್ತಾಗುತ್ತಿಲ್ಲ."),
    ("APPLICATION_STATUS_UNAVAILABLE", "kn-latn", "GSC number kottaru net nalli stage yavudu antha torstilla empty ide."),
    ("UNEXPLAINED_REJECTION", "en", "File abruptly marked closed negatively without issuing speaking endorsement or identifying defect."),
    ("UNEXPLAINED_REJECTION", "kn", "ಒಂದೇ ಒಂದು ಹಿಂಬರಹವೂ ಇಲ್ಲದೆ ನನ್ನ ಅರ್ಜಿಯನ್ನು ತಿರಸ್ಕರಿಸಿ ಮುಚ್ಚಿಬಿಟ್ಟಿದ್ದಾರೆ."),
    ("UNEXPLAINED_REJECTION", "kn-latn", "Yavude reason barade application close madbittiddare portal nalli."),
    ("DOCUMENT_VERIFICATION_ISSUE", "en", "Dealing official insists on 1985 ancestral RTC extract despite uploaded digital Bhoomi ownership folio."),
    ("DOCUMENT_VERIFICATION_ISSUE", "kn", "ಡಿಜಿಟಲ್ ಆರ್‌ಟಿಸಿ ಕೊಟ್ಟಿದ್ದರೂ ಹಳೆಯ ಮೂಲ ಪಹಣಿ ಬೇಕೇ ಬೇಕು ಎಂದು ತಡೆಹಿಡಿದಿದ್ದಾರೆ."),
    ("DOCUMENT_VERIFICATION_ISSUE", "kn-latn", "Aadhaar card haakidru mismatch antha hold madiddare verification table nalli."),
    ("TECHNICAL_PORTAL_ISSUE", "en", "Authentication token loops infinitely right after DSC signature dialogue when submitting building drawing."),
    ("TECHNICAL_PORTAL_ISSUE", "kn", "ಇ-ಸಹಿ ಮಾಡುವಾಗ ಬ್ರೌಸರ್ ಹ್ಯಾಂಗ್ ಆಗಿ ಅರ್ಜಿ ಸಲ್ಲಿಕೆ ಪೂರ್ಣವಾಗುತ್ತಿಲ್ಲ."),
    ("TECHNICAL_PORTAL_ISSUE", "kn-latn", "Login OTP baralla mathu PDF attach maduva button kelasa madtilla."),
    ("PROCEDURAL_COMPLEXITY", "en", "Revenue and urban town planning offices pass file back and forth arguing who holds issuing authority."),
    ("PROCEDURAL_COMPLEXITY", "kn", "ಯಾವ ಇಲಾಖೆಗೆ ಮೊದಲು ಅರ್ಜಿ ಸಲ್ಲಿಸಬೇಕು ಎಂಬ ನಿಯಮವೇ ಎರಡು ಕಡೆ ಬೇರೆ ಬೇರೆಯಾಗಿದೆ."),
    ("PROCEDURAL_COMPLEXITY", "kn-latn", "Two offices madhya rule confusion ide yavudu first step antha gothagtilla."),
    ("COMMUNICATION_GAP", "en", "Left five voicemails on notified appellate phone line and emailed grievance cell without single response."),
    ("COMMUNICATION_GAP", "kn", "ಸಹಾಯವಾಣಿ ಸಂಖ್ಯೆಗೆ ಕರೆ ಮಾಡಿದರೆ ಯಾರೂ ಫೋನ್ ಎತ್ತುತ್ತಿಲ್ಲ, ಪತ್ರಕ್ಕೂ ಉತ್ತರವಿಲ್ಲ."),
    ("COMMUNICATION_GAP", "kn-latn", "Helpline ring agutte aadre yaru mathadalla mail kuda reply illa."),
    ("SERVICE_ACCESSIBILITY", "en", "Ground floor e-kiosk shutter stays locked forcing elderly pension applicants up steep stairs."),
    ("SERVICE_ACCESSIBILITY", "kn", "ವೃದ್ಧರಿಗೆ ಮತ್ತು ದಿವ್ಯಾಂಗರಿಗೆ ಕಚೇರಿಯ ಮೊದಲ ಮಹಡಿ ಹತ್ತಲು ಲಿಫ್ಟ್ ಅಥವಾ ಸಹಾಯಕರೇ ಇಲ್ಲ."),
    ("SERVICE_ACCESSIBILITY", "kn-latn", "Halligala jana barokke gramsabha center close ide wheelchair darinu illa."),
    ("MANUAL_PROCESS_DEPENDENCY", "en", "Supervisor refused digital PDF acknowledgement and ordered blue bound docket with carbon-copy register entry."),
    ("MANUAL_PROCESS_DEPENDENCY", "kn", "ಆನ್‌ಲೈನ್ ಅರ್ಜಿ ಇದ್ದರೂ ಕೈಯಲ್ಲಿ ಬರೆದ ರಿಜಿಸ್ಟರ್ ಪುಸ್ತಕದಲ್ಲಿ ಸಹಿ ಹಾಕಲು ಒತ್ತಾಯಿಸುತ್ತಾರೆ."),
    ("MANUAL_PROCESS_DEPENDENCY", "kn-latn", "Online submit madidru hard copy bundle matte manual register entry kelthare."),
    ("PAYMENT_OR_FEE_ISSUE", "en", "Treasury Khajane-II debited Rs 250 twice yet application form demands fresh payment before unlock."),
    ("PAYMENT_OR_FEE_ISSUE", "kn", "ಖಜಾನೆ ಪಾವತಿ ಯಶಸ್ವಿಯಾದರೂ ಹಣ ಪಾವತಿಯಾಗಿಲ್ಲ ಎಂದು ಮತ್ತೆ ಶುಲ್ಕ ಕೇಳುತ್ತಿದೆ."),
    ("PAYMENT_OR_FEE_ISSUE", "kn-latn", "UPI inda double fee cut aagide aadre challan unpaid antha torstide."),
    ("OTHER_ADMINISTRATIVE_ISSUE", "en", "Token queue speaker in waiting shed malfunctions making elderly citizens miss turn announcements."),
    ("OTHER_ADMINISTRATIVE_ISSUE", "kn", "ಕಾಯುವ ಕೊಠಡಿಯಲ್ಲಿ ಟೋಕನ್ ಸಂಖ್ಯೆ ಪ್ರದರ್ಶನ ಫಲಕ ಹಾಗೂ ಫ್ಯಾನ್ ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ."),
    ("OTHER_ADMINISTRATIVE_ISSUE", "kn-latn", "Waiting hall nalli kudiyuva neeru mathu kuthukolloke bench vyavasthe sari illa."),
]


def run_followup() -> dict:
    CHALLENGE_PATH.write_text(
        json.dumps(
            [
                {"id": f"CHAL-{i:03d}", "category": c, "language": l, "text": t}
                for i, (c, l, t) in enumerate(_CHALLENGE_ITEMS)
            ],
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    payload = load_synthetic_ml_complaints(seed=20261209)
    raw = payload["records"]
    prep = []
    for r in raw:
        p = preprocess_governance_text(r["text"])
        prep.append({
            "category": r["category"],
            "language": r["language"],
            "template_family": r["template_family"],
            "raw_text": r["text"],
            "model_text": p["model_text"],
            "dedup_hash": p["dedup_hash"],
        })

    train_r, val_r, test_r = _group_stratified_split(prep, seed=20261209)

    train_fams = {r["template_family"] for r in train_r}
    val_fams = {r["template_family"] for r in val_r}
    test_fams = {r["template_family"] for r in test_r}

    train_hashes = {r["dedup_hash"] for r in train_r}
    test_hashes = {r["dedup_hash"] for r in test_r}
    unique_test_texts = len({r["raw_text"] for r in test_r})

    # Replicate WITH hints vs WITHOUT engineered concept hints (ablation)
    clf_with_hints = Pipeline([
        ("features", build_tfidf_vectorizer()),
        ("clf", CalibratedClassifierCV(LinearSVC(class_weight="balanced", C=1.0, random_state=20261209), cv=3, method="sigmoid")),
    ])
    clf_with_hints.fit([r["model_text"] for r in train_r], [r["category"] for r in train_r])

    clf_no_hints = Pipeline([
        ("features", build_tfidf_vectorizer()),
        ("clf", CalibratedClassifierCV(LinearSVC(class_weight="balanced", C=1.0, random_state=20261209), cv=3, method="sigmoid")),
    ])
    clf_no_hints.fit([r["raw_text"].lower() for r in train_r], [r["category"] for r in train_r])

    chal_X_hints = [preprocess_governance_text(t)["model_text"] for _, _, t in _CHALLENGE_ITEMS]
    chal_X_raw = [t.lower() for _, _, t in _CHALLENGE_ITEMS]
    chal_y = [c for c, _, _ in _CHALLENGE_ITEMS]

    pred_hints = list(clf_with_hints.predict(chal_X_hints))
    pred_raw = list(clf_no_hints.predict(chal_X_raw))

    test_pred_no_hints = list(clf_no_hints.predict([r["raw_text"].lower() for r in test_r]))

    per_lang_chal = {}
    for lg in ("en", "kn", "kn-latn"):
        idxs = [i for i, (_, l, _) in enumerate(_CHALLENGE_ITEMS) if l == lg]
        yt = [chal_y[i] for i in idxs]
        yp_h = [pred_hints[i] for i in idxs]
        yp_r = [pred_raw[i] for i in idxs]
        per_lang_chal[lg] = {
            "count": len(idxs),
            "accuracy_with_hints": round(float(accuracy_score(yt, yp_h)), 4),
            "accuracy_no_hints_ablation": round(float(accuracy_score(yt, yp_r)), 4),
        }

    out = {
        "leakage_and_partition_audit": {
            "template_family_overlap_train_val": len(train_fams & val_fams),
            "template_family_overlap_train_test": len(train_fams & test_fams),
            "exact_text_hash_overlap_train_test": len(train_hashes & test_hashes),
            "total_test_records": len(test_r),
            "unique_test_surface_texts": unique_test_texts,
            "avg_surface_repetitions_per_test_item": round(len(test_r) / max(1, unique_test_texts), 2),
            "test_language_counts": dict(Counter(r["language"] for r in test_r)),
            "validation_language_counts": dict(Counter(r["language"] for r in val_r)),
            "concept_hint_feature_effect_on_v2_test": {
                "with_hints_test_macro_f1": round(float(f1_score([r["category"] for r in test_r], list(clf_with_hints.predict([r["model_text"] for r in test_r])), average="macro", zero_division=0)), 4),
                "without_hints_test_macro_f1": round(float(f1_score([r["category"] for r in test_r], test_pred_no_hints, average="macro", zero_division=0)), 4),
            },
            "diagnosis": (
                "No train/test template_family or raw-text hash overlap occurred, and TF-IDF + SVM were fit strictly on Train. "
                "However, Test=1.0000 vs Val=0.7191 occurred due to: (1) low unique template diversity inside Test (avg high repetition per held-out phrasing), "
                "(2) _MULTILINGUAL_CONCEPT_HINTS mapping common words directly to category-aligned ml_* tokens across all splits, "
                "and (3) non-English minority scripts (hi/ta/te/ur/ml/mr/kn-latn) disproportionately landing in Validation rather than Test."
            ),
        },
        "separately_authored_challenge_evaluation": {
            "sample_size": len(_CHALLENGE_ITEMS),
            "categories_covered": len(set(chal_y)),
            "with_concept_hints": {
                "accuracy": round(float(accuracy_score(chal_y, pred_hints)), 4),
                "macro_f1": round(float(f1_score(chal_y, pred_hints, labels=COMPLAINT_TAXONOMY, average="macro", zero_division=0)), 4),
            },
            "without_concept_hints_pure_tfidf_ablation": {
                "accuracy": round(float(accuracy_score(chal_y, pred_raw)), 4),
                "macro_f1": round(float(f1_score(chal_y, pred_raw, labels=COMPLAINT_TAXONOMY, average="macro", zero_division=0)), 4),
            },
            "per_language": per_lang_chal,
        },
    }

    (EVAL_DIR / "phase6_followup_challenge.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return out


if __name__ == "__main__":
    print(json.dumps(run_followup(), indent=2, ensure_ascii=False))
