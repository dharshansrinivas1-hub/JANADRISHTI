# Janadrishti (ಜನದೃಷ್ಟಿ) — Verified RAG Architecture (Phase 3)

## 1. Design Principles & Zero-Fabrication Policy
1. **No Unsupported Statutory Defaults:** Legacy defaults (`retrieved_context.get("sla_days", 15)` and `service.get("sla_days", 15)`) were eliminated from `gemini_client.py` and `assistant_service.py`. When no verified rule exists, Janadrishti explicitly returns `"Verified information unavailable"` (`evidence_status`) without inventing deadlines, fees, or compensation claims.
2. **Authoritative Lifecycle Isolation:** Every uploaded PDF/DOCX/TXT/HTML/JSON document or fetched official webpage starts in `PENDING_VERIFICATION` and is excluded from citizen retrieval until explicitly promoted to `VERIFIED` by a System Administrator. `DRAFT`, `PENDING_VERIFICATION`, `REJECTED`, `SUPERSEDED`, and `ARCHIVED` documents—as well as future or expired `effective_date` entries—are filtered out before scoring.
3. **Public-Only Embedding Boundary:** `assert_public_knowledge_only(...)` in `embedding_service.py` enforces that private citizen complaints, chats, and restricted Module C workflow logs are never transmitted to an external embedding endpoint.

---

## 2. Document Ingestion & Chunking Pipeline (`app/services/knowledge_pipeline.py`)
1. **Validation & Security Guards:** Extension allowlist (`.pdf`, `.docx`, `.txt`, `.html`, `.htm`, `.json`), size ceiling (`<= 10 MB`), ZIP/OOXML uncompressed limit (`<= 25 MB`), SHA-256 duplicate prevention, DNS/IP SSRF filter blocking loopback (`127.0.0.0/8`), RFC1918 private subnets, link-local / cloud metadata (`169.254.169.254`), and unvalidated HTTP redirects.
2. **Text Extraction & Honest OCR Handling:** Page-preserving `pypdf` PDF parsing, `python-docx` paragraph & table extraction, script-stripping `HTMLParser`, and UTF-8 JSON/TXT parsing. If a scanned PDF contains `< 40` meaningful characters, optional `pytesseract` OCR runs only when installed; otherwise ingestion is explicitly refused with `INSUFFICIENT_SCANNED_TEXT_OCR_UNAVAILABLE` rather than falsely claiming OCR success.
3. **Prompt-Injection Scrubbing & Unicode Normalization:** `NFKC` Unicode normalization and regex/detector filtering strip untrusted instruction overrides before chunk storage.
4. **Structure-Aware Chunking:** Configurable `RAG_CHUNK_TOKENS` (default `600`, within `500–800`) and `RAG_CHUNK_OVERLAP_TOKENS` (default `100`, within `80–120`). Splits align on statutory section/clause/Kannada headings (`Section`, `Rule`, `Clause`, `ಅಧ್ಯಾಯ`, `ಕಲಂ`, `ನಿಯಮ`) while preserving `section_identifier`, `page_reference`, and `token_count`.

---

## 3. Hybrid Retrieval & Citation Validation (`app/services/rag_retriever.py`)
1. **Cross-Language Query Expansion:** Bilingual term bridging (`_CROSS_LANG_BRIDGE`) maps Kannada script, Kanglish transliterations, Hindi, Tamil, Telugu, and Urdu governance queries onto canonical statutory/English concepts cleanly alongside multilingual embeddings.
2. **BM25 + Semantic Cosine + Reciprocal Rank Fusion (RRF):**
   \[
   \text{RRF}(d) = \frac{1}{60 + \text{rank}_{\text{BM25}}(d)} + \frac{1}{60 + \text{rank}_{\text{Semantic}}(d)} + \text{metadata\_authority\_boost}(d)
   \]
3. **Abstention & Conflict Detection:** Concrete non-meta topic tokens require grounded overlap (or high neural semantic similarity `>= 0.78`) so out-of-domain queries abstain cleanly (`100%` abstention on benchmark unknown queries). Divergent SLA clauses across active documents trigger `evidence_status = "Conflicting information"`.
4. **Citation Verification (`validate_response_citations`):** Any `[CITE-N]` tag emitted by Gemini is checked against actual retrieved chunks; fabricated citation markers are stripped (`[Unverified citation removed]`), and user-facing cards display only verified title, issuing authority, section/clause, page reference, effective date, and official URL—never internal `chunk_id`, vectors, SQL, or prompts.
