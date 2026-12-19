# Janadrishti — Phase 3 RAG Evaluation Results & Methodology

## 1. Evaluation Dataset (`backend/tests/data/rag_eval_dataset.json`)
A manually reviewed 12-item benchmark covering:
- Known Sakala statutory deadlines (`REV-INCOME`, `REV-KHATA`, `FCS-RATION`, `CENT-PASSPORT`)
- Out-of-domain / unknown services requiring clean abstention (`Deep Sea Submarine Permit`, `unverified municipal pet festival tax permit`)
- Compensation applicability & RTI Section 7(1) / Lokayukta escalation rules
- Native Kannada script (`kn`) & cross-language transliterated Kanglish (`kn-latn`) queries mapping to English/bilingual statutory chunks

Benchmark runners: [backend/app/services/rag_evaluator.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/services/rag_evaluator.py) and [scripts/evaluate_rag.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/scripts/evaluate_rag.py).

---

## 2. Measured Comparison — Live `gemini-embedding-001` Index (`13` Docs, `24` Chunks)
Measured directly after syncing all `24` chunks to `gemini-embedding-001` (`top_k = 3`, `k_RRF = 60`):

| Metric | Keyword Only (BM25) | Semantic Only (`gemini-embedding-001`) | Hybrid (BM25 + Semantic RRF) |
| :--- | :---: | :---: | :---: |
| **Precision@3** | `0.4833` | `0.4833` | `0.4833` |
| **Recall@3** | `1.0000` | `1.0000` | **`1.0000`** |
| **MRR (Mean Reciprocal Rank)** | `1.0000` | `0.9500` | **`1.0000`** |
| **Citation Coverage** | `1.0000` | `1.0000` | **`1.0000`** |
| **Correct Abstention Rate** | `1.0000` | `1.0000` | **`1.0000`** |
| **Unsupported Claim Rate** | `0.0000` | `0.0000` | **`0.0000`** |
| **Cross-Language Recall (`kn` / `kn-latn`)** | `1.0000` | `1.0000` | **`1.0000`** |
| **Avg Latency (ms)** | `7.90 ms` | `646.02 ms` *(uncached API calls)* | **`16.90 ms`** *(warm cache)* |
| **P95 Latency (ms)** | `22.81 ms` | `1628.56 ms` | **`24.66 ms`** |

---

## 3. Offline Deterministic Embedding Mode (`local-multilingual-ngram-v1`)
Measured cleanly with zero external network dependency (`allow_external_embed=False`):

| Mode | Precision@3 | Recall@3 | MRR | Abstention | Unsupported Rate | Cross-Lang Recall | Avg / P95 Latency |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Keyword (BM25)** | `0.4833` | `1.0` | `1.0` | `1.0` | `0.0` | `1.0` | `23.51 / 106.70 ms` |
| **Semantic (Local)** | `0.4833` | `1.0` | `0.9` | `1.0` | `0.0` | `1.0` | `16.54 / 18.94 ms` |
| **Hybrid (RRF)** | `0.4833` | `1.0` | `0.95` | `1.0` | `0.0` | `1.0` | `15.57 / 16.07 ms` |

---

## 4. Analytical Justification & Limitations
- **Why Hybrid RRF Was Selected:** Dense embeddings (`gemini-embedding-001`) provide robust multilingual semantic paraphrase handling, whereas BM25 anchors exact Sakala service codes and statutory section numbers (`Section 7(1)`, `REV-INCOME`) and pushed Hybrid MRR from `0.95` back to **`1.0000`**. Combining both with concrete-topic abstention gating (`sem_scores < 0.78` when named service nouns mismatch) prevented dense vectors from over-matching unknown permits (`"Deep Sea Submarine Permit"`).
- **Honest Scope Limitation:** Current evaluation covers 12 curated governance/abstention items over 13 baseline verified documents (`24` chunks); live citation generation with Gemini LLM depends on prompt adherence + post-generation `[CITE-N]` validation, and uploaded scanned PDFs without local Tesseract binaries cleanly refuse OCR rather than guessing characters.
