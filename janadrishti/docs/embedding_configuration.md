# Janadrishti — Multilingual Embedding Architecture & Configuration

## 1. Model Separation & Environment Configuration
Janadrishti strictly separates generative text synthesis from dense vector indexing inside [backend/app/config.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/config.py):
- **Text Generation Model (`GEMINI_MODEL`):** `gemini-2.5-flash`
- **Multilingual Embedding Model (`GEMINI_EMBEDDING_MODEL`):** `gemini-embedding-001` *(verified live against Google GenAI SDK `embed_content` API supporting `RETRIEVAL_DOCUMENT` & `RETRIEVAL_QUERY` tasks across 100+ languages including Kannada, Hindi, Tamil, Telugu, Malayalam, Urdu, and English)*
- **Chunking Hyperparameters:** `RAG_CHUNK_TOKENS=600` (500–800 window) and `RAG_CHUNK_OVERLAP_TOKENS=100` (80–120 window)

API keys remain exclusively in `backend/.env` and are never emitted to logs, frontend bundles, or API payloads.

---

## 2. Caching, Incremental Sync & Privacy Isolation ([embedding_service.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/services/embedding_service.py))
- **Incremental Indexing (`sync_document_chunks`):** Tracks `KnowledgeChunk.embedding_model` and `embedding_dim`. Rebuilds skip unchanged chunks (`skipped_unchanged`) unless `force_rebuild=True` or the configured target model changes.
- **Outdated Index Detection (`detect_outdated_embeddings`):** Reports exact counts of `current_chunks`, `missing_embeddings`, and `outdated_embeddings` on the Admin Knowledge Base dashboard.
- **Bounded LRU Query/Chunk Cache & Retry Backoff:** `_EMBEDDING_CACHE` (max `1024` SHA-256 keyed vectors) prevents redundant API round-trips; transient `429`/network errors retry with bounded backoff before falling back cleanly.
- **Privacy Guard (`assert_public_knowledge_only`):** Explicitly raises `PermissionError` if `private_grievance`, `citizen_chat`, `citizen_draft`, or `confidential_workflow` scopes are ever passed to external embedding APIs.

---

## 3. Deterministic Offline Multilingual Fallback
When offline or quota-limited, `local_multilingual_vector(text, dim=256)` computes normalized BLAKE2b word + character-trigram hashed projections over `normalize_multilingual_query` across Latin and Indian Unicode blocks (`0900–0D7F`, `0600–06FF`, `1C50–1C7F`, `ABC0–ABFF`), recording `embedding_model="local-multilingual-ngram-v1"` and `embedding_status="INDEXED_LOCAL_FALLBACK"` transparently.
