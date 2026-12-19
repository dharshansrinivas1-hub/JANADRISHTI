"""Phase 3 Multilingual Embedding Engine — strictly isolated from generative LLM calls."""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import time
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

from google import genai
from google.genai import types
from sqlalchemy.orm import Session

from app.ai.language import normalize_multilingual_query
from app.config import settings
from app.models import KnowledgeChunk, KnowledgeDocument

logger = logging.getLogger(__name__)

_LOCAL_VECTOR_DIM = 256
_MAX_CACHE_ENTRIES = 1024
_EMBEDDING_CACHE: "OrderedDict[str, List[float]]" = OrderedDict()

_FORBIDDEN_PRIVATE_SOURCES = {
    "private_grievance",
    "citizen_chat",
    "citizen_draft",
    "confidential_workflow",
}


def assert_public_knowledge_only(source_scope: str) -> None:
    """Block unauthorized transmission of private citizen or confidential workflow records to external embedding APIs."""
    if source_scope in _FORBIDDEN_PRIVATE_SOURCES:
        raise PermissionError(
            f"Blocked external embedding transmission for protected scope '{source_scope}'."
        )


def _cache_get(key: str) -> Optional[List[float]]:
    val = _EMBEDDING_CACHE.get(key)
    if val is not None:
        _EMBEDDING_CACHE.move_to_end(key)
    return val


def _cache_put(key: str, vec: List[float]) -> None:
    _EMBEDDING_CACHE[key] = vec
    _EMBEDDING_CACHE.move_to_end(key)
    while len(_EMBEDDING_CACHE) > _MAX_CACHE_ENTRIES:
        _EMBEDDING_CACHE.popitem(last=False)


def local_multilingual_vector(text: str, dim: int = _LOCAL_VECTOR_DIM) -> List[float]:
    """Deterministic cross-script character n-gram & bilingual token hashed vector fallback."""
    _, enriched = normalize_multilingual_query(text or "")
    cleaned = enriched.lower().strip()
    vec = [0.0] * dim
    if not cleaned:
        return vec

    words = re.findall(r"[a-z0-9\u0900-\u0d7f\u0600-\u06ff\u1c50-\u1c7f\uabc0-\uabff]+", cleaned)
    for w in words:
        h = int(hashlib.blake2b(w.encode("utf-8"), digest_size=8).hexdigest(), 16)
        idx = h % dim
        sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
        vec[idx] += sign * 2.0
        if len(w) >= 3:
            for i in range(len(w) - 2):
                tri = w[i : i + 3]
                ht = int(hashlib.blake2b(tri.encode("utf-8"), digest_size=8).hexdigest(), 16)
                vec[ht % dim] += 1.0 if ((ht >> 8) & 1) == 0 else -1.0

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return dot / (na * nb)


class EmbeddingService:
    """Manages Gemini multilingual embeddings (`gemini-embedding-001`) with local multilingual fallback."""

    def __init__(self) -> None:
        self._client: Optional[genai.Client] = None
        self._configured_key: str = ""
        self.last_provider_used: str = "uninitialized"
        self.last_error: Optional[str] = None

    def _get_client(self) -> Optional[genai.Client]:
        api_key = (settings.GEMINI_API_KEY or "").strip()
        if not api_key:
            self._client = None
            self._configured_key = ""
            return None
        if self._client is None or self._configured_key != api_key:
            timeout_ms = max(4000, int(settings.GEMINI_TIMEOUT_SECONDS * 1000))
            self._client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=timeout_ms),
            )
            self._configured_key = api_key
        return self._client

    @property
    def active_model_label(self) -> str:
        return settings.GEMINI_EMBEDDING_MODEL or "gemini-embedding-001"

    def embed_texts(
        self,
        texts: List[str],
        *,
        task_type: str = "RETRIEVAL_DOCUMENT",
        source_scope: str = "verified_knowledge_base",
        allow_external: bool = True,
    ) -> Tuple[List[List[float]], str]:
        """Generate normalized vectors for a batch of texts, returning (vectors, model_tag)."""
        assert_public_knowledge_only(source_scope)
        if not texts:
            return [], self.active_model_label

        model_name = self.active_model_label
        results: List[Optional[List[float]]] = [None] * len(texts)
        missing_indices: List[int] = []

        for idx, txt in enumerate(texts):
            cache_key = f"{model_name}:{task_type}:{hashlib.sha256((txt or '').encode('utf-8')).hexdigest()}"
            cached = _cache_get(cache_key)
            if cached is not None:
                results[idx] = cached
            else:
                missing_indices.append(idx)

        client = self._get_client() if allow_external else None
        if missing_indices and client is not None:
            batch_size = 24
            try:
                for start in range(0, len(missing_indices), batch_size):
                    sub_indices = missing_indices[start : start + batch_size]
                    sub_texts = [texts[i] for i in sub_indices]
                    vectors = self._call_gemini_embed(client, model_name, sub_texts, task_type)
                    for i, vec in zip(sub_indices, vectors):
                        results[i] = vec
                        cache_key = f"{model_name}:{task_type}:{hashlib.sha256((texts[i] or '').encode('utf-8')).hexdigest()}"
                        _cache_put(cache_key, vec)
                self.last_provider_used = model_name
                self.last_error = None
                return [r if r is not None else local_multilingual_vector(texts[i]) for i, r in enumerate(results)], model_name
            except Exception as exc:
                self.last_error = f"{type(exc).__name__}"
                logger.warning(f"Gemini embedding API fallback triggered ({type(exc).__name__}); using local multilingual hashed vectors.")

        # Local deterministic multilingual fallback
        fallback_tag = "local-multilingual-ngram-v1"
        for i in range(len(texts)):
            if results[i] is None:
                vec = local_multilingual_vector(texts[i])
                results[i] = vec
                cache_key = f"{fallback_tag}:{task_type}:{hashlib.sha256((texts[i] or '').encode('utf-8')).hexdigest()}"
                _cache_put(cache_key, vec)
        self.last_provider_used = fallback_tag
        return [r for r in results if r is not None], fallback_tag

    def _call_gemini_embed(
        self,
        client: genai.Client,
        model_name: str,
        contents: List[str],
        task_type: str,
    ) -> List[List[float]]:
        max_attempts = 2
        for attempt in range(max_attempts):
            try:
                resp = client.models.embed_content(
                    model=model_name,
                    contents=contents,
                    config=types.EmbedContentConfig(task_type=task_type),
                )
                embs = getattr(resp, "embeddings", None) or []
                if len(embs) != len(contents):
                    raise RuntimeError("Embedding count mismatch from API.")
                return [list(e.values) for e in embs]
            except Exception as exc:
                msg = str(exc).lower()
                if attempt + 1 < max_attempts and any(k in msg for k in ("429", "quota", "timeout", "unavailable", "503")):
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("Unreachable")

    def embed_query(self, query: str, allow_external: bool = True) -> Tuple[List[float], str]:
        vectors, tag = self.embed_texts(
            [query],
            task_type="RETRIEVAL_QUERY",
            source_scope="verified_query",
            allow_external=allow_external,
        )
        return (vectors[0] if vectors else local_multilingual_vector(query)), tag

    def detect_outdated_embeddings(self, db: Session, target_model: Optional[str] = None) -> Dict[str, int]:
        target = target_model or self.active_model_label
        chunks = db.query(KnowledgeChunk).all()
        total = len(chunks)
        missing = 0
        outdated = 0
        current = 0
        for ch in chunks:
            if not ch.embedding_json:
                missing += 1
            elif ch.embedding_model != target:
                outdated += 1
            else:
                current += 1
        return {
            "total_chunks": total,
            "current_chunks": current,
            "missing_embeddings": missing,
            "outdated_embeddings": outdated,
            "target_model": target,
        }

    def sync_document_chunks(
        self,
        db: Session,
        *,
        doc_id: Optional[int] = None,
        force_rebuild: bool = False,
        allow_external: bool = True,
    ) -> Dict[str, Any]:
        """Generate or refresh embeddings only for chunks missing them or outdated."""
        q = db.query(KnowledgeChunk)
        if doc_id is not None:
            q = q.filter(KnowledgeChunk.doc_id == doc_id)
        chunks = q.order_by(KnowledgeChunk.doc_id.asc(), KnowledgeChunk.chunk_index.asc()).all()

        target_model = self.active_model_label if (allow_external and settings.GEMINI_API_KEY) else "local-multilingual-ngram-v1"
        to_embed: List[KnowledgeChunk] = []
        skipped = 0

        for ch in chunks:
            if not force_rebuild and ch.embedding_json and ch.embedding_model == target_model:
                skipped += 1
                continue
            to_embed.append(ch)

        if not to_embed:
            return {
                "updated_chunks": 0,
                "skipped_unchanged": skipped,
                "embedding_model": target_model,
                "status": "UP_TO_DATE",
            }

        texts = [f"{ch.section_identifier or ''}\n{ch.chunk_text}".strip() for ch in to_embed]
        vectors, model_used = self.embed_texts(
            texts,
            task_type="RETRIEVAL_DOCUMENT",
            source_scope="verified_knowledge_base",
            allow_external=allow_external,
        )

        touched_docs: set[int] = set()
        for ch, vec in zip(to_embed, vectors):
            ch.embedding_json = json.dumps(vec)
            ch.embedding_model = model_used
            ch.embedding_dim = len(vec)
            touched_docs.add(ch.doc_id)

        for did in touched_docs:
            doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.doc_id == did).first()
            if doc:
                doc.embedding_model = model_used
                doc.embedding_status = "INDEXED" if model_used == self.active_model_label else "INDEXED_LOCAL_FALLBACK"

        db.commit()
        return {
            "updated_chunks": len(to_embed),
            "skipped_unchanged": skipped,
            "embedding_model": model_used,
            "status": "INDEXED" if model_used == self.active_model_label else "INDEXED_LOCAL_FALLBACK",
        }


embedding_service = EmbeddingService()
