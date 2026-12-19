"""Phase 6 Feature Extraction: Dual TF-IDF (Word + Char-WB) & Multilingual Semantic Embeddings."""
from __future__ import annotations

import hashlib
import logging
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion

from app.services.embedding_service import (
    _LOCAL_VECTOR_DIM as DEFAULT_EMBEDDING_DIM,
    embedding_service,
    local_multilingual_vector as encode_local_embedding,
)

logger = logging.getLogger(__name__)

_EMBED_CACHE: Dict[str, List[float]] = {}


def build_tfidf_vectorizer(
    *,
    word_max_features: int = 8000,
    char_max_features: int = 8000,
) -> FeatureUnion:
    """
    Build unfitted scikit-learn FeatureUnion combining word-level (1,2) and char_wb (3,5) TF-IDF.
    Character n-grams preserve Kannada, Indic, and Kanglish morphological roots without English stemming.
    """
    return FeatureUnion([
        (
            "word_tfidf",
            TfidfVectorizer(
                ngram_range=(1, 2),
                max_features=word_max_features,
                min_df=1,
                sublinear_tf=True,
                token_pattern=r"(?u)[\w\u0600-\u0DFF\-]{2,}",
            ),
        ),
        (
            "char_tfidf",
            TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=(3, 5),
                max_features=char_max_features,
                min_df=1,
                sublinear_tf=True,
            ),
        ),
    ])


def compute_semantic_embeddings(
    texts: List[str],
    *,
    allow_external_embed: bool = False,
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
    batch_size: int = 24,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    Generate L2-normalized semantic embeddings with hash caching & privacy boundaries.
    Restricted internal or non-authorized records never leave the server for external API calls.
    """
    if not texts:
        return np.zeros((0, DEFAULT_EMBEDDING_DIM), dtype=np.float32), {
            "embedding_model": "none",
            "cache_hits": 0,
            "external_used": False,
        }

    # Strict privacy/source gate before external Gemini embedding API
    can_use_external = (
        allow_external_embed
        and source_classification not in {"AUTHORIZED_INTERNAL_GOVERNMENT"}
    )

    results: List[Optional[List[float]]] = [None] * len(texts)
    missing_indices: List[int] = []
    missing_texts: List[str] = []
    cache_hits = 0

    provider_tag = "gemini-embedding-001" if can_use_external else "local-multilingual-hash-256"

    for i, txt in enumerate(texts):
        key = f"{provider_tag}:{hashlib.sha256((txt or '').encode('utf-8')).hexdigest()}"
        if key in _EMBED_CACHE:
            results[i] = _EMBED_CACHE[key]
            cache_hits += 1
        else:
            missing_indices.append(i)
            missing_texts.append(txt or "")

    used_model = "local-multilingual-hash-256"
    if missing_texts:
        if can_use_external:
            try:
                vecs: List[List[float]] = []
                for start in range(0, len(missing_texts), batch_size):
                    chunk = missing_texts[start : start + batch_size]
                    chunk_vecs, ext_model = embedding_service.embed_texts(
                        chunk,
                        task_type="CLUSTERING",
                        source_scope=source_classification.lower(),
                        allow_external=True,
                    )
                    if not chunk_vecs or len(chunk_vecs) != len(chunk):
                        raise RuntimeError("External embedding provider unavailable or incomplete batch.")
                    vecs.extend(chunk_vecs)
                    used_model = ext_model
                for idx_pos, vec in zip(missing_indices, vecs):
                    results[idx_pos] = vec
                    key = f"{provider_tag}:{hashlib.sha256((texts[idx_pos] or '').encode('utf-8')).hexdigest()}"
                    _EMBED_CACHE[key] = vec
            except Exception as exc:
                logger.warning(f"External embedding fallback to local deterministic embeddings: {type(exc).__name__}")
                used_model = "local-multilingual-hash-256"
                for idx_pos in missing_indices:
                    vec = encode_local_embedding(texts[idx_pos])
                    results[idx_pos] = vec
                    key = f"local-multilingual-hash-256:{hashlib.sha256((texts[idx_pos] or '').encode('utf-8')).hexdigest()}"
                    _EMBED_CACHE[key] = vec
        else:
            for idx_pos in missing_indices:
                vec = encode_local_embedding(texts[idx_pos])
                results[idx_pos] = vec
                key = f"{provider_tag}:{hashlib.sha256((texts[idx_pos] or '').encode('utf-8')).hexdigest()}"
                _EMBED_CACHE[key] = vec
    elif can_use_external:
        used_model = "gemini-embedding-001"

    mat = np.array(results, dtype=np.float32)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms = np.where(norms == 0.0, 1.0, norms)
    mat = mat / norms

    return mat, {
        "embedding_model": used_model,
        "cache_hits": cache_hits,
        "computed_fresh": len(missing_texts),
        "dimension": int(mat.shape[1]),
        "external_used": used_model.startswith("gemini-"),
    }
