"""Phase 3 Hybrid RAG Retrieval Engine (BM25 + Multilingual Embeddings + RRF + Citation Validation)."""
from __future__ import annotations

import json
import math
import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy.orm import Session

from app.ai.language import detect_language, normalize_multilingual_query
from app.models import KnowledgeChunk, KnowledgeDocument
from app.services.embedding_service import cosine_similarity, embedding_service, local_multilingual_vector

_STOPWORDS = {
    "what", "where", "when", "which", "who", "whom", "whose", "why", "how",
    "the", "and", "for", "with", "from", "into", "about", "that", "this",
    "are", "was", "were", "will", "can", "could", "should", "would", "have",
    "has", "had", "does", "did", "not", "you", "your", "want", "need",
    "karnataka", "government", "india", "please", "tell", "give", "claim",
    "under", "within", "allowed", "required", "many",
    "is", "in", "an", "at", "by", "on", "of", "to", "or", "as", "be",
    "do", "it", "no", "so", "up", "if", "my", "we", "me", "us",
    "ಯಾವ", "ಹೇಗೆ", "ಎಷ್ಟು", "ಬಗ್ಗೆ", "ದಯವಿಟ್ಟು", "ನನಗೆ", "ಯಾರು", "ಯಾವುವು",
}

_META_LEGAL_TOKENS = {
    "sakala", "deadline", "sla", "statutory", "working", "days", "service",
    "apply", "application", "certificate", "rule", "rules", "penalty",
    "compensation", "daily", "section", "act", "procedure", "process",
    "portal", "online", "office", "authority", "eligible", "unverified",
    "document", "documents", "details", "status", "delay", "delayed",
    "2005", "2011", "500", "20", "18", "30", "15", "rs",
}

_CROSS_LANG_BRIDGE = {
    "ಆದಾಯ": "income certificate",
    "ಜಾತಿ": "caste certificate",
    "ಖಾತಾ": "khata transfer property",
    "ನೀರು": "water supply connection bwssb",
    "ಚಾಲನಾ": "driving license dl transport rto",
    "ಪಡಿತರ": "ration card food civil supplies",
    "ಕಟ್ಟಡ": "building plan sanction bbmp",
    "ಪಾಸ್ಪೋರ್ಟ್": "passport application renewal",
    "ವಿದ್ಯುತ್": "electricity connection bescom",
    "ಋಣಭಾರ": "encumbrance certificate kaveri",
    "ಭೂಮಿ": "land conversion rtc mutation bhoomi",
    "ಆರ್‌ಟಿಐ": "rti right to information section 6",
    "ಲೋಕಾಯುಕ್ತ": "lokayukta complaint maladministration",
    "ಗಡುವು": "sakala deadline sla working days",
    "ವಿಳಂಬ": "delay appeal sakala",
    "ದಾಖಲೆ": "required documents",
    "ಪರಿಹಾರ": "compensation penalty section 18",
    "आय": "income certificate",
    "जाति": "caste certificate",
    "राशन": "ration card",
    "வருமான": "income certificate",
    "ஆதாயம்": "income certificate",
    "ఆదాయ": "income certificate",
    "آمدنی": "income certificate",
    "khata": "khata transfer property bbmp",
    "aaday": "income certificate",
    "aadhaya": "income certificate",
    "jaati": "caste certificate",
    "paditara": "ration card",
    "gadu": "sakala deadline sla",
    "daakhale": "required documents",
}


def _tokenize_multilingual(text: str) -> List[str]:
    _, enriched = normalize_multilingual_query(text or "")
    extra: List[str] = []
    lowered = enriched.lower()
    for src, tgt in _CROSS_LANG_BRIDGE.items():
        if src in lowered:
            extra.append(tgt)
    merged = f"{lowered} {' '.join(extra)}".strip()
    tokens = re.findall(r"[a-z0-9\u0900-\u0d7f\u0600-\u06ff]{2,}", merged)
    return [t for t in tokens if t not in _STOPWORDS]


def _extract_bridged_terms(text: str) -> List[str]:
    _, enriched = normalize_multilingual_query(text or "")
    lowered = enriched.lower()
    bridged: List[str] = []
    for src, tgt in _CROSS_LANG_BRIDGE.items():
        if src in lowered:
            for w in re.findall(r"[a-z0-9]{2,}", tgt):
                if w not in _STOPWORDS and w not in _META_LEGAL_TOKENS:
                    bridged.append(w)
    return bridged


def _is_date_applicable(doc: KnowledgeDocument, ref_date: str) -> bool:
    eff = (doc.effective_date or "").strip()
    exp = (doc.expiry_or_superseded_date or "").strip()
    if eff and eff > ref_date:
        return False
    if exp and exp < ref_date:
        return False
    return True


def _bm25_scores(query_tokens: List[str], corpus_tokens: List[List[str]], k1: float = 1.5, b: float = 0.75) -> List[float]:
    n_docs = len(corpus_tokens)
    if n_docs == 0 or not query_tokens:
        return [0.0] * n_docs

    avg_dl = sum(len(doc) for doc in corpus_tokens) / max(1, n_docs)
    df: Dict[str, int] = {}
    for doc_toks in corpus_tokens:
        for tok in set(doc_toks):
            df[tok] = df.get(tok, 0) + 1

    scores: List[float] = []
    unique_q = list(dict.fromkeys(query_tokens))
    for doc_toks in corpus_tokens:
        dl = len(doc_toks)
        tf: Dict[str, int] = {}
        for t in doc_toks:
            tf[t] = tf.get(t, 0) + 1
        s = 0.0
        for q in unique_q:
            if q not in tf:
                continue
            n_q = df.get(q, 0)
            idf = math.log((n_docs - n_q + 0.5) / (n_q + 0.5) + 1.0)
            freq = tf[q]
            denom = freq + k1 * (1.0 - b + b * (dl / max(1.0, avg_dl)))
            s += idf * ((freq * (k1 + 1.0)) / max(1e-9, denom))
        scores.append(s)
    return scores


def _detect_sla_conflict(results: List[Dict[str, Any]]) -> Tuple[bool, Optional[str]]:
    """Detect conflicting statutory deadline figures across retrieved documents for the same service."""
    if len(results) < 2:
        return False, None

    sla_pairs: List[Tuple[str, str]] = []
    for item in results:
        text = item["chunk_text"]
        m = re.search(r"(?:SLA\s*(?:Deadline)?|working\s*days)\D{0,12}(\d{1,3})", text, re.IGNORECASE)
        if m:
            sla_pairs.append((m.group(1), item["document_title"]))
    distinct_vals = {p[0] for p in sla_pairs}
    if len(distinct_vals) > 1:
        titles = ", ".join(dict.fromkeys(p[1] for p in sla_pairs[:3]))
        return True, (
            f"Retrieved documents state differing deadlines ({', '.join(sorted(distinct_vals))} days) across: {titles}. "
            f"Prefer the latest effective verified document or confirm on the official portal."
        )
    return False, None


def retrieve_verified_evidence(
    db: Session,
    query: str,
    *,
    top_k: int = 5,
    mode: str = "hybrid",
    department: Optional[str] = None,
    service_name: Optional[str] = None,
    document_category: Optional[str] = None,
    language: Optional[str] = None,
    reference_date: Optional[str] = None,
    include_unverified: bool = False,
    allow_external_embed: bool = True,
) -> Dict[str, Any]:
    """Retrieve grounded evidence chunks combining BM25, multilingual embeddings, metadata filtering & RRF."""
    ref_day = reference_date or date.today().isoformat()
    q_clean = (query or "").strip()
    q_lang = detect_language(q_clean)
    q_tokens = _tokenize_multilingual(q_clean)

    doc_query = db.query(KnowledgeDocument)
    if not include_unverified:
        doc_query = doc_query.filter(KnowledgeDocument.verification_status == "VERIFIED")
    if department:
        doc_query = doc_query.filter(KnowledgeDocument.department.ilike(f"%{department.strip()}%"))
    if service_name:
        doc_query = doc_query.filter(KnowledgeDocument.service_name.ilike(f"%{service_name.strip()}%"))
    if document_category:
        doc_query = doc_query.filter(KnowledgeDocument.document_category == document_category.strip())

    all_docs = doc_query.all()
    docs_by_id: Dict[int, KnowledgeDocument] = {}
    excluded_expired = 0
    for d in all_docs:
        if not include_unverified and not _is_date_applicable(d, ref_day):
            excluded_expired += 1
            continue
        docs_by_id[d.doc_id] = d

    if not docs_by_id:
        return {
            "query": q_clean,
            "query_language": q_lang,
            "mode": mode,
            "results": [],
            "citations": [],
            "evidence_status": "Verified information unavailable",
            "conflicting_sources": False,
            "conflict_note": None,
            "limitations": "No verified and currently effective knowledge documents matched your filter criteria.",
            "excluded_outdated_count": excluded_expired,
        }

    chunks = (
        db.query(KnowledgeChunk)
        .filter(KnowledgeChunk.doc_id.in_(list(docs_by_id.keys())))
        .order_by(KnowledgeChunk.doc_id.asc(), KnowledgeChunk.chunk_index.asc())
        .all()
    )
    if not chunks or not q_tokens:
        return {
            "query": q_clean,
            "query_language": q_lang,
            "mode": mode,
            "results": [],
            "citations": [],
            "evidence_status": "Verified information unavailable",
            "conflicting_sources": False,
            "conflict_note": None,
            "limitations": "Knowledge base has no searchable chunks matching this query.",
            "excluded_outdated_count": excluded_expired,
        }

    # Precompute BM25 lexical corpus tokens
    corpus_tokens = [
        _tokenize_multilingual(f"{docs_by_id[ch.doc_id].title} {docs_by_id[ch.doc_id].service_name or ''} {ch.section_identifier or ''} {ch.chunk_text}")
        for ch in chunks
    ]
    bm25 = _bm25_scores(q_tokens, corpus_tokens)

    # Compute dense query vector matched to chunk vector dimensionality
    first_stored_vec = None
    first_stored_model = None
    for ch in chunks:
        if ch.embedding_json:
            try:
                first_stored_vec = json.loads(ch.embedding_json)
                first_stored_model = ch.embedding_model
                break
            except Exception:
                pass

    use_external_for_query = (
        allow_external_embed
        and first_stored_model != "local-multilingual-ngram-v1"
        and mode in {"semantic", "hybrid"}
    )
    q_vec_external, q_embed_tag = (
        embedding_service.embed_query(q_clean, allow_external=use_external_for_query)
        if mode in {"semantic", "hybrid"}
        else ([], "none")
    )
    q_vec_local = local_multilingual_vector(q_clean)

    sem_scores: List[float] = []
    for ch, c_toks in zip(chunks, corpus_tokens):
        if mode == "keyword":
            sem_scores.append(0.0)
            continue
        vec = None
        if ch.embedding_json:
            try:
                vec = json.loads(ch.embedding_json)
            except Exception:
                vec = None
        if vec and len(vec) == len(q_vec_external):
            s = cosine_similarity(q_vec_external, vec)
        else:
            doc_local = vec if (vec and len(vec) == len(q_vec_local)) else local_multilingual_vector(ch.chunk_text)
            s = cosine_similarity(q_vec_local, doc_local)
        sem_scores.append(max(0.0, s))

    n = len(chunks)
    bm25_order = sorted(range(n), key=lambda i: bm25[i], reverse=True)
    sem_order = sorted(range(n), key=lambda i: sem_scores[i], reverse=True)
    bm25_rank = {idx: rank + 1 for rank, idx in enumerate(bm25_order)}
    sem_rank = {idx: rank + 1 for rank, idx in enumerate(sem_order)}

    from app.ai.language import HINGLISH_MARKERS, KANGLISH_MARKERS
    k_rrf = 60.0
    bridged_terms = _extract_bridged_terms(q_clean)
    _intent_fillers = {
        "madbeku", "madodu", "madi", "madu", "beku", "hege", "yavaga", "yaavaga",
        "nanna", "namma", "illa", "aagide", "agide", "kaise", "karna", "chahiye",
        "batao", "check", "want", "need", "open", "status", "apply", "application",
        "file", "submit", "procedure", "how", "what", "which", "details", "info",
        "eshtu", "sigutte", "pramanapatra", "pramana", "patra", "dina", "dinagalu",
        "ಸಲ್ಲಿಸಬೇಕು", "ಹೇಗೆ", "ಎಷ್ಟು", "ಬಂದಿಲ್ಲ", "ಮಾಡಬೇಕು", "ಮಾಡಿ", "ಸಲ್ಲಿಸಿ", "ದಿನ", "ದಿನಗಳು",
    }
    _translits = set(KANGLISH_MARKERS) | set(HINGLISH_MARKERS) | {
        src.lower() for src in _CROSS_LANG_BRIDGE if src.isascii()
    } | {"aadhaya", "jaathi", "pramanapatra", "eshtu", "sigutte"}
    _harmless_context_oov = {
        "brother", "sister", "mother", "father", "parent", "parents", "cousin",
        "friend", "neighbour", "neighbor", "home", "house", "address", "correction",
        "duplicate", "lost", "renewal", "urgent", "today", "tomorrow", "yesterday",
        "week", "month", "year", "months", "weeks", "office", "taluk", "hobli", "ward",
        "bengaluru", "bangalore", "mysuru", "mysore", "hubballi", "mangaluru",
        "district", "village", "town", "city", "sir", "madam", "please", "kindly",
        "help", "delay", "delayed", "pending", "overdue", "rejected", "rejection",
        "online", "offline", "download", "print", "update", "change", "track",
        "commission", "second", "first", "third", "authority", "officer", "board",
        "mission", "department", "rules", "rule", "process", "fee", "fees", "bill",
    }
    corpus_df: Dict[str, int] = {}
    for c_toks in corpus_tokens:
        for tok in set(c_toks):
            corpus_df[tok] = corpus_df.get(tok, 0) + 1

    concrete_q_tokens = [
        t for t in dict.fromkeys(q_tokens)
        if t not in _META_LEGAL_TOKENS and t not in _intent_fillers and not t.isdigit()
    ]
    unverified_oov_tokens = [
        t for t in concrete_q_tokens
        if t.isascii()
        and corpus_df.get(t, 0) == 0
        and t not in _harmless_context_oov
        and t not in _translits
    ]
    scored_indices: List[Tuple[int, float]] = []
    for i, ch in enumerate(chunks):
        doc = docs_by_id[ch.doc_id]
        doc_tok_set = set(corpus_tokens[i])
        # Require meaningful lexical OR semantic signal so completely unrelated queries abstain properly
        if bm25[i] < 0.8 and sem_scores[i] < 0.35:
            continue
        bridged_match = any(bt in doc_tok_set for bt in bridged_terms)
        matched_concrete = sum(1 for t in concrete_q_tokens if t in doc_tok_set) if concrete_q_tokens else 0
        # Reject out-of-domain / impossible qualified-entity queries (e.g. "Martian land", "Moon colony khata")
        # EVEN when a partial domain term matches via bridge.
        if (
            unverified_oov_tokens
            and len(concrete_q_tokens) >= 2
            and (matched_concrete / len(concrete_q_tokens)) < 0.85
            and sem_scores[i] < 0.78
        ):
            continue
        if concrete_q_tokens and not bridged_match:
            if matched_concrete == 0 and sem_scores[i] < 0.78:
                continue
            # Require majority concrete-topic coverage when the query names >= 3 specific non-meta terms
            if len(concrete_q_tokens) >= 3 and (matched_concrete / len(concrete_q_tokens)) < 0.50 and sem_scores[i] < 0.78:
                continue

        if mode == "keyword":
            score = bm25[i]
        elif mode == "semantic":
            score = sem_scores[i]
        else:
            score = (1.0 / (k_rrf + bm25_rank[i])) + (1.0 / (k_rrf + sem_rank[i]))
            if language and doc.language == language:
                score += 0.002
            if doc.source_classification == "VERIFIED_PUBLIC_GOVERNMENT":
                score += 0.002
            if doc.effective_date and doc.effective_date >= "2026-01-01":
                score += 0.001
            # Slight extra weight if lexical tokens strongly match service title
            if bm25[i] >= 2.0:
                score += 0.004

        scored_indices.append((i, score))

    scored_indices.sort(key=lambda pair: pair[1], reverse=True)
    top_pairs = scored_indices[:top_k]

    results: List[Dict[str, Any]] = []
    citations: List[Dict[str, Any]] = []
    for rank_pos, (idx, rrf_score) in enumerate(top_pairs, start=1):
        ch = chunks[idx]
        doc = docs_by_id[ch.doc_id]
        excerpt = re.sub(r"\s+", " ", ch.chunk_text).strip()[:320]
        cite_label = f"CITE-{rank_pos}"
        item = {
            "cite_label": cite_label,
            "doc_code": doc.doc_code,
            "document_title": doc.title,
            "issuing_authority": doc.issuing_authority,
            "official_source_url": doc.official_source_url,
            "document_category": doc.document_category,
            "department": doc.department,
            "service_name": doc.service_name,
            "section_or_clause": ch.section_identifier,
            "page_number": ch.page_reference,
            "effective_date": doc.effective_date,
            "document_version": doc.document_version,
            "verification_status": doc.verification_status,
            "source_classification": doc.source_classification,
            "language": doc.language,
            "chunk_text": ch.chunk_text,
            "excerpt": excerpt,
            "bm25_score": round(bm25[idx], 4),
            "semantic_score": round(sem_scores[idx], 4),
            "hybrid_score": round(rrf_score, 5),
            # Keep internal IDs strictly backend-side for admin/eval, never exposed to citizens
            "_doc_id": doc.doc_id,
        }
        results.append(item)
        citations.append({
            "source_id": doc.doc_code,
            "cite_label": cite_label,
            "title": doc.title,
            "document_title": doc.title,
            "issuing_authority": doc.issuing_authority,
            "section_or_clause": ch.section_identifier or "Overview",
            "page_number": ch.page_reference,
            "url": doc.official_source_url or "",
            "official_source_url": doc.official_source_url or "",
            "effective_date": doc.effective_date or "",
            "date": doc.effective_date or "",
            "excerpt": excerpt,
            "snippet": f"{doc.issuing_authority} | {ch.section_identifier or 'Section'} — {excerpt[:180]}",
            "original_language": doc.language,
            "verification_status": doc.verification_status,
            "source_type": "verified_rag_document",
            "is_official": True,
        })

    conflicting, conflict_note = _detect_sla_conflict(results)
    if not results:
        evidence_status = "Verified information unavailable"
        limitations = "No verified document in the knowledge base contains authoritative rules for this specific query."
    elif conflicting:
        evidence_status = "Conflicting information"
        limitations = conflict_note
    elif len(results) >= 2 and (results[0]["bm25_score"] >= 1.5 or results[0]["semantic_score"] >= 0.45):
        evidence_status = "Verified supporting evidence"
        limitations = None
    else:
        evidence_status = "Limited supporting evidence"
        limitations = "Only limited matching excerpts were found in the current verified knowledge collection; please confirm specifics on the linked official portal."

    return {
        "query": q_clean,
        "query_language": q_lang,
        "mode": mode,
        "embedding_provider": q_embed_tag,
        "results": results,
        "citations": citations,
        "evidence_status": evidence_status,
        "conflicting_sources": conflicting,
        "conflict_note": conflict_note,
        "limitations": limitations,
        "excluded_outdated_count": excluded_expired,
    }


def validate_response_citations(
    reply_text: str,
    retrieved_citations: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Verify any [CITE-N] markers emitted by Gemini against actual retrieved chunk citations."""
    valid_labels = {c["cite_label"]: c for c in retrieved_citations}
    found_tags = re.findall(r"\[CITE-(\d+)\]", reply_text or "")
    cited_valid: List[Dict[str, Any]] = []
    rejected_fabricated: List[str] = []
    seen: Set[str] = set()
    cleaned_reply = reply_text or ""

    for num_str in found_tags:
        label = f"CITE-{num_str}"
        if label in valid_labels:
            if label not in seen:
                cited_valid.append(valid_labels[label])
                seen.add(label)
        else:
            rejected_fabricated.append(label)
            cleaned_reply = cleaned_reply.replace(f"[{label}]", "[Unverified citation removed]")

    # Include verified citations cleanly if assistant gave a grounded answer even without inline [CITE-N] tags
    final_citations = cited_valid if cited_valid else retrieved_citations[:3]
    return {
        "cleaned_text": cleaned_reply,
        "validated_citations": final_citations,
        "rejected_fabricated_citations": rejected_fabricated,
        "citation_correctness_ok": len(rejected_fabricated) == 0,
    }
