import argparse
import asyncio
import json
import os
import re
import statistics
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("ENVIRONMENT", "development")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base
from backend.app.infrastructure.db.models import DBNotebook, DBUser
from backend.app.infrastructure.llm.manager import LLMManager
from backend.app.infrastructure.vector.qdrant_store import vector_store
from backend.app.pipeline.validator_graph import run_validation_pipeline
from backend.app.utils.search_tools import SearchTools

BENCHMARK_PATH = Path(__file__).resolve().parent / "benchmark_20.json"
CORPUS_PATH = Path(__file__).resolve().parent / "offline_corpus.json"
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"


def _norm_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def _matches_target(work: Dict[str, Any], target: Dict[str, Any]) -> bool:
    target_arxiv = (target.get("arxiv_id") or "").lower()
    work_url = (work.get("url") or "").lower()
    work_arxiv = (work.get("arxiv_id") or "").lower()
    if target_arxiv and (target_arxiv in work_url or target_arxiv == work_arxiv):
        return True
    target_norm = _norm_title(target["title"])
    work_norm = _norm_title(work.get("title", ""))
    return bool(target_norm and work_norm and (target_norm == work_norm or target_norm in work_norm))


async def evaluate_benchmark(mode: str = "corpus", limit: int = 20, use_llm: bool = False) -> Dict[str, Any]:
    cases: List[Dict[str, Any]] = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))[:limit]
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    user_id = "eval-user"
    db.add(DBUser(id=user_id, email="eval@intellex.local", role="Researcher"))
    db.commit()

    orig_parallel = SearchTools.parallel_search
    orig_enrich = SearchTools.enrich_full_text
    orig_get_provider = LLMManager.get_provider

    if mode == "corpus":
        corpus: List[Dict[str, Any]] = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))

        async def _corpus_search(queries: List[str], max_per_source: int = 10):
            return [dict(item) for item in corpus], {"arxiv_corpus": {"status": "ok", "count": len(corpus), "errors": []}}

        async def _skip_enrich(works: List[Dict[str, Any]], max_fetch: int = 5):
            return works

        SearchTools.parallel_search = staticmethod(_corpus_search)
        SearchTools.enrich_full_text = staticmethod(_skip_enrich)

    if not use_llm:
        def _no_llm(*args, **kwargs):
            raise RuntimeError("LLM disabled for retrieval/verification benchmark")

        LLMManager.get_provider = staticmethod(_no_llm)

    hits = 0
    verified_citations = 0
    total_citations = 0
    latencies: List[float] = []
    per_case: List[Dict[str, Any]] = []

    try:
        for case in cases:
            nb_id = f"eval-{case['id']}-{uuid.uuid4().hex[:6]}"
            raw_idea = f"{case['problem']} Method: {case['method']} Data: {case['data']}"
            db.add(DBNotebook(id=nb_id, user_id=user_id, title=case["id"], raw_idea=raw_idea, status="READY"))
            db.commit()

            spec = {
                "title": f"Eval {case['id']}",
                "problem": case["problem"],
                "method": case["method"],
                "data": case["data"],
                "domain": case["domain"],
                "search_queries": case["search_queries"],
            }

            t0 = time.monotonic()
            state = await run_validation_pipeline(nb_id, user_id, raw_idea, spec, db)
            elapsed = round(time.monotonic() - t0, 3)
            latencies.append(elapsed)
            await vector_store.delete_notebook_vectors(user_id, nb_id)

            top_10 = state.get("top_10_works") or []
            found = any(_matches_target(w, case) for w in top_10)
            if found:
                hits += 1

            comps = list((state.get("comparisons") or {}).values())
            case_total = len(comps)
            case_verified = sum(1 for c in comps if c.get("verified"))
            total_citations += case_total
            verified_citations += case_verified

            row = {
                "id": case["id"],
                "target_arxiv_id": case["arxiv_id"],
                "recall_hit": found,
                "top_10_count": len(top_10),
                "verified_citations": case_verified,
                "total_citations": case_total,
                "latency_s": elapsed,
            }
            per_case.append(row)
            print(json.dumps(row))
    finally:
        SearchTools.parallel_search = orig_parallel
        SearchTools.enrich_full_text = orig_enrich
        LLMManager.get_provider = orig_get_provider
        db.close()
        engine.dispose()

    sorted_lat = sorted(latencies)
    p50 = round(statistics.median(sorted_lat), 3) if sorted_lat else 0.0
    p95_idx = min(len(sorted_lat) - 1, max(0, int(0.95 * len(sorted_lat)) - 1))
    p95 = round(sorted_lat[p95_idx], 3) if sorted_lat else 0.0

    summary = {
        "mode": mode,
        "use_llm": use_llm,
        "evaluated_cases": len(cases),
        "recall_at_10": round(hits / max(1, len(cases)), 4),
        "citation_accuracy": round(verified_citations / max(1, total_citations), 4),
        "verified_citations": verified_citations,
        "total_citations": total_citations,
        "latency_mean_s": round(statistics.mean(latencies), 3) if latencies else 0.0,
        "latency_p50_s": p50,
        "latency_p95_s": p95,
        "cases": per_case,
    }
    RESULTS_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["corpus", "live"], default="corpus")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--use-llm", action="store_true")
    args = parser.parse_args()
    summary = asyncio.run(evaluate_benchmark(mode=args.mode, limit=args.limit, use_llm=args.use_llm))
    print(json.dumps({k: v for k, v in summary.items() if k != "cases"}, indent=2))


if __name__ == "__main__":
    main()
