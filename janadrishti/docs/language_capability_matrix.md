# 25-Language Capability Matrix

Exposed dynamically via `GET /api/languages/capabilities` (`backend/app/ai/language.py`).
Status definitions: `manually_verified` | `implemented` | `provider_dependent` | `experimental` | `unavailable`.

| Code | Language | Scripts | Dir | UI | AI / Trans | RAG | ML Eval | PDF / DOCX | STT / TTS | Validation / Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `kn` | Kannada (ಕನ್ನಡ) | Kannada, Kanglish | LTR | manually_verified | provider_dependent | implemented | implemented | implemented | provider_dependent | Primary jurisdiction reviewed; OS voice pack dependent |
| `en` | English | Latin | LTR | manually_verified | provider_dependent | implemented | implemented | implemented | provider_dependent | Primary jurisdiction reviewed; deterministic offline fallback |
| `hi` | Hindi (हिन्दी) | Devanagari, Hinglish | LTR | implemented | provider_dependent | implemented | implemented | implemented | provider_dependent | Tested in multilingual benchmark; legal review pending |
| `ta` | Tamil (தமிழ்) | Tamil | LTR | implemented | provider_dependent | implemented | implemented | implemented | provider_dependent | Tested in multilingual benchmark; legal review pending |
| `te` | Telugu (తెలుగు) | Telugu | LTR | implemented | provider_dependent | implemented | implemented | implemented | provider_dependent | Tested in multilingual benchmark; legal review pending |
| `ur` | Urdu (اردو) | Perso-Arabic | RTL | implemented | provider_dependent | implemented | experimental | implemented | provider_dependent | RTL & HarfBuzz PDF verified; native legal review pending |
| `ks` | Kashmiri (کٲشُر) | Perso-Arabic, Dev. | RTL | implemented | provider_dependent | implemented | unavailable | implemented | unavailable | RTL layout & PDF verified; browser speech unavailable |
| `ml`, `mr`, `bn`, `gu`, `pa`, `or` | 6 Major Indic | Native scripts | LTR | implemented | provider_dependent | implemented | unavailable | implemented | provider_dependent | Key parity & PDF/DOCX verified; ML not benchmarked |
| `as`, `kok`, `ne`, `sa`, `sd`, `mai`, `doi`, `brx` | 8 Regional/Sched. | Native scripts | LTR | implemented | provider_dependent | implemented | unavailable | implemented | unavailable/exp. | Speech unavailable/limited; native review pending |
| `tcy`, `kfa` | Tulu, Kodava | Kannada script | LTR | implemented | experimental | experimental | unavailable | implemented | unavailable | Rendered in Kannada script; STT/TTS unavailable |
| `sat`, `mni` | Santali, Manipuri | Ol Chiki, Meitei Mayek | LTR | implemented | provider_dependent | implemented | unavailable | provider_dependent | unavailable | Requires host Noto Ol Chiki / Meitei Mayek fonts for PDF |
