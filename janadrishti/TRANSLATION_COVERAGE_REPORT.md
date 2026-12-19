# JANADRISHTI — Translation Coverage Report (`v1.0.1-academic`)

**Generated:** 2026-12-10  
**Measurement Source:** Dynamic computation via `backend/app/services/translation_manager.py` (`compute_all_language_metrics`) across `frontend/src/i18n/locales/*/translation.json` plus Vitest `app.test.jsx` structural & placeholder parity assertions.

## 1. Summary Metrics

- **Canonical English Key Count (`locales/en/translation.json`):** **`568` keys** (expanded from `213` pre-fix keys across 18 namespaces including `rti`, `complaint`, `sakala`, `tracker`, `grievances`, `myRti`, `services`, `assistant`, `oversight`, `admin`, `status`, `departments`, `servicesList`, `legacyUi`, `docLang`).
- **Supported Language Packs:** **25 / 25 enabled**.
- **Structural Key Completeness (`completeness_pct`):** **`100.0%` (`568 / 568` available, `0` missing, `0` empty)** across all 25 packs.
- **Placeholder Parity Mismatches (`{{...}}`):** **`0`** across all 25 packs.
- **Kannada Romanized IAST Strings Remaining:** **`0`** (all `82` legacy IAST keys re-translated into Kannada script).

## 2. Per-Language Measured Breakdown

| Code | Required | Available | Missing | Empty | Unused | Suspected EN Fallback | Structural Completeness | UI Translation Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `kn` (Kannada) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `en` (English) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `hi` (Hindi) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `ta` (Tamil) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `te` (Telugu) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `ur` (Urdu, RTL) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `ml` (Malayalam) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `mr` (Marathi) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `bn` (Bengali) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `gu` (Gujarati) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `pa` (Punjabi) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `or` (Odia) | 568 | 568 | 0 | 0 | 0 | 5 | 100.0% | 99.12% |
| `as` (Assamese) | 568 | 568 | 0 | 0 | 0 | 1 | 100.0% | 99.82% |
| `kok` (Konkani) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `tcy` (Tulu) | 568 | 568 | 0 | 0 | 0 | 1 | 100.0% | 99.82% |
| `kfa` (Kodava) | 568 | 568 | 0 | 0 | 0 | 1 | 100.0% | 99.82% |
| `ne` (Nepali) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `sa` (Sanskrit) | 568 | 568 | 0 | 0 | 0 | 1 | 100.0% | 99.82% |
| `sd` (Sindhi) | 568 | 568 | 0 | 0 | 0 | 3 | 100.0% | 99.47% |
| `ks` (Kashmiri, RTL) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `mai` (Maithili) | 568 | 568 | 0 | 0 | 0 | 1 | 100.0% | 99.82% |
| `doi` (Dogri) | 568 | 568 | 0 | 0 | 0 | 1 | 100.0% | 99.82% |
| `brx` (Bodo) | 568 | 568 | 0 | 0 | 0 | 0 | 100.0% | 100.0% |
| `sat` (Santali) | 568 | 568 | 0 | 0 | 0 | 1 | 100.0% | 99.82% |
| `mni` (Manipuri) | 568 | 568 | 0 | 0 | 0 | 1 | 100.0% | 99.82% |

*Note on the `1–5` flagged items in `or`, `as`, `tcy`, `kfa`, `sa`, `sd`, `mai`, `doi`, `sat`, `mni`: these correspond to official English/acronym administrative labels such as `EN Fallback`, `Module C`, `RTC / Pahani`, `Khata Extract`, `Khata Transfer`, and `Encumbrance Certificate` retained intentionally in bilingual administrative context.*

## 3. Quality & Disclaimer Alignment

Structural completeness (`100.0%`) strictly measures key presence and non-empty strings relative to the `568`-key canonical schema, while `ui_translation_coverage_pct` (`99.12%–100.0%`) deducts suspected untranslated English fallbacks. Neither metric replaces native-speaker or certified legal review for statutory notices.
