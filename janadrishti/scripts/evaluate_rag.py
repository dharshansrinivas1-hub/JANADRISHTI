#!/usr/bin/env python3
"""Run Phase 3 Verified RAG comparison benchmark (Keyword vs Semantic vs Hybrid RRF) on the current DB."""
from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal, Base, ensure_schema_upgrades, engine
from app.services.knowledge_pipeline import bootstrap_verified_baseline_knowledge
from app.services.rag_evaluator import run_benchmark_comparison


def main() -> int:
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)
    db = SessionLocal()
    try:
        bootstrap_verified_baseline_knowledge(db, allow_external_embed=False)
        report = run_benchmark_comparison(db, allow_external_embed=False)
        print(json.dumps(report, indent=2))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
