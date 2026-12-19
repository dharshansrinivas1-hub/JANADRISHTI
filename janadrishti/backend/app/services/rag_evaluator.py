"""Quantitative RAG Benchmarking Suite comparing Keyword (BM25), Semantic, and Hybrid (RRF)."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.services.rag_retriever import retrieve_verified_evidence


DEFAULT_EVAL_PATH = Path(__file__).resolve().parents[2] / "tests" / "data" / "rag_eval_dataset.json"


def _p95(values: List[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)
    return round(ordered[idx], 2)


def evaluate_retrieval_mode(
    db: Session,
    dataset: List[Dict[str, Any]],
    *,
    mode: str = "hybrid",
    top_k: int = 3,
    allow_external_embed: bool = False,
) -> Dict[str, Any]:
    """Measure Precision@K, Recall@K, MRR, Abstention, Cross-Language Recall, and Latency for a retrieval mode."""
    precisions: List[float] = []
    recalls: List[float] = []
    mrrs: List[float] = []
    latencies_ms: List[float] = []
    cross_lang_hits = 0
    cross_lang_total = 0
    abstain_expected = 0
    abstain_correct = 0
    citation_eligible = 0
    citation_present = 0
    unsupported_claims = 0

    for item in dataset:
        expected = set(item.get("expected_doc_codes") or [])
        expect_abstain = bool(item.get("expect_abstain", False))
        prohibited = [p.lower() for p in (item.get("prohibited_claims") or [])]

        t0 = time.perf_counter()
        out = retrieve_verified_evidence(
            db,
            item["query"],
            top_k=top_k,
            mode=mode,
            allow_external_embed=allow_external_embed,
        )
        elapsed = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed)

        returned_codes = [r["doc_code"] for r in out.get("results", [])]
        top1_excerpt = out["results"][0]["chunk_text"].lower() if out.get("results") else ""

        if expect_abstain:
            abstain_expected += 1
            if not returned_codes or out["evidence_status"] == "Verified information unavailable":
                abstain_correct += 1
            else:
                unsupported_claims += 1
            continue

        citation_eligible += 1
        if returned_codes:
            citation_present += 1

        hits = [c for c in returned_codes if c in expected]
        precisions.append(len(set(hits)) / max(1, len(returned_codes)))
        recalls.append(len(set(hits)) / max(1, len(expected)))

        rr = 0.0
        for rank, code in enumerate(returned_codes, start=1):
            if code in expected:
                rr = 1.0 / rank
                break
        mrrs.append(rr)

        if any(p in top1_excerpt for p in prohibited):
            unsupported_claims += 1

        if item.get("language") != "en":
            cross_lang_total += 1
            if hits:
                cross_lang_hits += 1

    total_items = max(1, len(dataset))
    return {
        "mode": mode,
        "top_k": top_k,
        "dataset_size": len(dataset),
        "precision_at_k": round(sum(precisions) / max(1, len(precisions)), 4),
        "recall_at_k": round(sum(recalls) / max(1, len(recalls)), 4),
        "mrr": round(sum(mrrs) / max(1, len(mrrs)), 4),
        "citation_coverage": round(citation_present / max(1, citation_eligible), 4),
        "correct_abstention_rate": round(abstain_correct / max(1, abstain_expected), 4),
        "unsupported_claim_rate": round(unsupported_claims / total_items, 4),
        "cross_language_recall": round(cross_lang_hits / max(1, cross_lang_total), 4),
        "avg_latency_ms": round(sum(latencies_ms) / max(1, len(latencies_ms)), 2),
        "p95_latency_ms": _p95(latencies_ms),
    }


def run_benchmark_comparison(
    db: Session,
    dataset_path: Path = DEFAULT_EVAL_PATH,
    allow_external_embed: bool = False,
) -> Dict[str, Any]:
    with open(dataset_path, "r", encoding="utf-8") as f:
        dataset = json.load(f)
    return {
        mode: evaluate_retrieval_mode(db, dataset, mode=mode, top_k=3, allow_external_embed=allow_external_embed)
        for mode in ("keyword", "semantic", "hybrid")
    }
