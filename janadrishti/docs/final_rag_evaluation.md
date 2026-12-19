# Janadrishti — Final RAG & Grounded Retrieval Evaluation Report

## 1. Retrieval Architecture
- **Knowledge Base Scope:** `13` verified baseline documents (`24` chunks) indexed cleanly across Karnataka Sakala rules (`rules_catalog.json`), RTI Act 2005 overview (`STAT-RTI-2005-KA`), and Karnataka Lokayukta / Janaspandana guidance (`STAT-LOKAYUKTA-KA`).
- **Chunking & Embeddings:** `600`-token structure-aware chunks (`100`-token overlap), separated `gemini-embedding-001` external vectors alongside deterministic offline `local-multilingual-hash-256` embeddings, combined via **Reciprocal Rank Fusion (RRF, `k=60`)** over BM25 lexical scores and cosine similarity.
- **No-Hallucination & OOV Guardrails:** Phase 3 removed all default `15`-day SLA fallbacks. Phase 10 added `unverified_oov_tokens` entity rejection independent of cross-language bridges (`rag_retriever.py`) and tightened Kanglish filler token normalization (`language.py`).

## 2. Historical & Final RAG Evaluation Results

### Phase 3 Grounded Citation Suite ([rag_eval_dataset.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/tests/data/rag_eval_dataset.json))
- Executed via `scripts/evaluate_rag.py` (`test_phase3_rag.py`): **`Hybrid MRR = 1.0`**, **`Recall@3 = 1.0`**, **`Abstention Accuracy = 1.0`**, **`Unsupported Claim Rate = 0.0`**, average latency **`16.90 ms`**.

### Phase 9 vs. Phase 10 Multilingual RAG Progression
- **Phase 9 Historical Suite (`Q086–Q100`):** `13/15` (`86.67%`). Failures: `Q095` (`"Martian land registration fee"` false positive) and `Q099` (`"Income certificate apply madbeku"` missed match).
- **Phase 10 Corrected Suite (`Q086–Q100`):** **`15/15` (`100.0%`)**, median latency `24.67 ms`, P95 `25.55 ms`.
- **Phase 10 Disjoint Holdout (`H037–H048`):** **`12/12` (`100.0%`)**, including Kannada queries (`"ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ ಸಕಾಲ ಎಷ್ಟು ದಿನ"`), Kanglish (`"khata transfer madbeku procedure"`), and `6/6` impossible out-of-domain abstentions (`"Moon colony khata transfer"`, `"Saturn water connection permit"`, `"Time travel RTI fee Karnataka"`).

### Phase 10 Mode Ablation Across 27 Queries ([phase10_comparative_eval.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_comparative_eval.json))
| Retrieval Mode | Total Queries | Positives Matched (`16`) | Out-of-Domain Abstained (`11`) | Recall (%) | Specificity (%) | Overall Accuracy (%) | Median / P95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---|
| **Keyword (BM25 + Guardrails)** | 27 | 16 / 16 | 11 / 11 | 100.0% | 100.0% | 100.0% | `7.23 ms / 7.88 ms` |
| **Semantic (`local-hash-256` + Guardrails)** | 27 | 16 / 16 | 11 / 11 | 100.0% | 100.0% | 100.0% | `25.33 ms / 25.71 ms` |
| **Hybrid (BM25 + Semantic RRF `k=60`)** | 27 | 16 / 16 | 11 / 11 | 100.0% | 100.0% | 100.0% | `25.22 ms / 29.27 ms` |

> **Methodological Interpretation:** Because `retrieve_verified_evidence` applies identical deterministic query-normalization, cross-language bridging, concrete-token coverage, and OOV entity guards prior to mode scoring on the compact `24`-chunk baseline, all 3 modes match accuracy (`100%`) while BM25 exhibits lower CPU latency (`7.23 ms` vs `25.22 ms`). Semantic and Hybrid RRF gain clearer ranking separation on larger uploaded multi-department PDFs where lexical phrasing diverges from citizen terminology.
