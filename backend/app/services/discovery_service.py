import re
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
import networkx as nx
import structlog
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.infrastructure.db.models import (
    DBCandidateWork,
    DBEntity,
    DBGraphEdge,
    DBWorkComparison,
)
from backend.app.services.integrity_engine import IntegrityEngine

logger = structlog.get_logger(__name__)

_ALGORITHM_PATTERNS = [
    "transformer", "bert", "roberta", "deberta", "gpt", "llama", "bge",
    "minilm", "gnn", "graph neural network", "cnn", "lstm", "xgboost",
    "random forest", "svm", "bm25", "rag", "retrieval-augmented",
    "cross-encoder", "bi-encoder", "colbert", "diffusion", "reinforcement learning",
]
_DATASET_PATTERNS = [
    "pubmedqa", "scifact", "ms marco", "ms-marco", "mimic-iv", "mimic-iii",
    "hotpotqa", "fever", "nq", "natural questions", "squad", "imagenet",
    "cifar", "arxiv", "pubmed", "beir", "glue", "superglue", "mmlu",
]
_METRIC_PATTERNS = [
    "recall@10", "recall@5", "ndcg", "mrr", "map", "auroc", "auc",
    "f1", "accuracy", "precision", "recall", "bleu", "rouge", "rmse", "mae",
]


def _extract_entities_from_text(text: str, category_patterns: List[str]) -> List[tuple[str, str]]:
    lower = (text or "").lower()
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text or "") if s.strip()]
    found: List[tuple[str, str]] = []
    for pat in category_patterns:
        if re.search(rf"\b{re.escape(pat)}\b", lower):
            quote = next((s for s in sentences if pat in s.lower()), "")
            found.append((pat, quote[:320]))
    return found


def _extract_sentence_matching(text: str, keywords: tuple[str, ...]) -> tuple[str, str]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text or "") if s.strip()]
    for s in sentences:
        low = s.lower()
        if any(k in low for k in keywords):
            return s[:220], s[:320]
    return "not reported", ""


def _extract_dataset_size(text: str) -> str:
    m = re.search(
        r"\b(\d[\d,]*\s*(?:k|m|million|thousand)?\s*(?:samples|examples|papers|documents|patients|queries|pairs|instances|rows))\b",
        text or "",
        re.IGNORECASE,
    )
    return m.group(1) if m else ""


async def fetch_openalex_work_metadata(works: List[DBCandidateWork]) -> Dict[str, Dict[str, Any]]:
    results: Dict[str, Dict[str, Any]] = {}
    if settings.ENVIRONMENT.lower() == "test":
        return results

    async with httpx.AsyncClient(timeout=8.0) as client:
        for w in works[:20]:
            params: Dict[str, Any] = {
                "select": "id,doi,title,publication_year,cited_by_count,is_retracted,type,primary_location,referenced_works",
                "mailto": settings.POLITE_EMAIL,
            }
            if settings.OPENALEX_API_KEY:
                params["api_key"] = settings.OPENALEX_API_KEY

            try:
                if w.doi:
                    clean_doi = w.doi.replace("https://doi.org/", "").strip()
                    res = await client.get(f"https://api.openalex.org/works/https://doi.org/{clean_doi}", params=params)
                    if res.status_code == 200:
                        results[w.id] = res.json()
                        continue
                if w.title:
                    params["search"] = w.title[:160]
                    params["per-page"] = 1
                    res = await client.get("https://api.openalex.org/works", params=params)
                    if res.status_code == 200:
                        items = res.json().get("results") or []
                        if items:
                            results[w.id] = items[0]
            except Exception as exc:
                logger.debug("openalex_enrichment_skipped", work_id=w.id, error=str(exc))
    return results


def compute_source_reliability(work: DBCandidateWork, oa: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    oa = oa or {}
    is_retracted = bool(oa.get("is_retracted", False))
    cited_by = int(oa.get("cited_by_count") or 0)
    work_type = str(oa.get("type") or "").lower()
    primary_loc = oa.get("primary_location") or {}
    source_obj = primary_loc.get("source") or {}
    venue_type = str(source_obj.get("type") or "").lower()

    meta_fields = [
        bool(work.title),
        bool(work.year),
        bool(work.authors),
        bool(work.venue),
        bool(work.doi),
        bool(work.abstract_text),
    ]
    completeness = sum(meta_fields) / len(meta_fields)

    if venue_type in ("journal", "conference") or work_type == "article":
        venue_score = 1.0
        peer_review_status = "peer-reviewed_venue"
    elif "arxiv" in (work.venue or "").lower() or work.source_provider == "arxiv":
        venue_score = 0.65
        peer_review_status = "preprint"
    else:
        venue_score = 0.55
        peer_review_status = "web_or_unverified"

    current_year = datetime.now(timezone.utc).year
    try:
        pub_year = int(str(work.year or current_year)[:4])
    except ValueError:
        pub_year = current_year
    age = max(1, current_year - pub_year)
    age_norm_cites = min(1.0, (cited_by / age) / 25.0) if cited_by > 0 else 0.2

    raw_score = 0.4 * completeness + 0.35 * venue_score + 0.25 * age_norm_cites
    final_score = 0.0 if is_retracted else round(min(1.0, raw_score), 3)

    return {
        "work_id": work.id,
        "title": work.title,
        "year": work.year or "",
        "venue": work.venue or source_obj.get("display_name") or "Unknown",
        "doi": work.doi or "",
        "peer_review_status": peer_review_status,
        "cited_by_count": cited_by,
        "metadata_completeness": round(completeness, 2),
        "is_retracted": is_retracted,
        "reliability_score": final_score,
        "alert": "RETRACTED_PAPER: Do not rely on this work without verifying correction notices." if is_retracted else None,
    }


def _build_citation_and_knowledge_graph(
    notebook_id: str,
    works: List[DBCandidateWork],
    oa_map: Dict[str, Dict[str, Any]],
    db: Session,
) -> Dict[str, Any]:
    db.query(DBEntity).filter(DBEntity.notebook_id == notebook_id).delete()
    db.query(DBGraphEdge).filter(DBGraphEdge.notebook_id == notebook_id).delete()

    nodes: Dict[str, Dict[str, Any]] = {}
    edges: List[Dict[str, Any]] = []
    cite_graph = nx.DiGraph()

    oa_id_to_work: Dict[str, DBCandidateWork] = {}
    for w in works:
        nid = f"paper:{w.id}"
        oa = oa_map.get(w.id, {})
        if oa.get("id"):
            oa_id_to_work[oa["id"]] = w
        cite_graph.add_node(nid)
        nodes[nid] = {
            "id": nid,
            "label": w.title[:70],
            "type": "paper",
            "year": w.year or "",
            "is_retracted": bool(oa.get("is_retracted", False)),
            "cited_by_count": int(oa.get("cited_by_count") or 0),
        }

    ref_to_citing: Dict[str, List[str]] = defaultdict(list)

    for w in works:
        p_node = f"paper:{w.id}"
        oa = oa_map.get(w.id, {})
        for ref_oa_id in (oa.get("referenced_works") or [])[:40]:
            ref_to_citing[ref_oa_id].append(w.id)
            target_w = oa_id_to_work.get(ref_oa_id)
            if target_w and target_w.id != w.id:
                t_node = f"paper:{target_w.id}"
                cite_graph.add_edge(p_node, t_node)
                edge_row = DBGraphEdge(
                    id=str(uuid.uuid4()),
                    notebook_id=notebook_id,
                    source_id=p_node,
                    target_id=t_node,
                    relation_type="cites",
                    weight=1.0,
                )
                db.add(edge_row)
                edges.append({"source": p_node, "target": t_node, "relation": "cites", "weight": 1.0})

        for author in (w.authors or [])[:3]:
            a_id = f"author:{author.lower().strip()}"
            if a_id not in nodes:
                nodes[a_id] = {"id": a_id, "label": author, "type": "author"}
                db.add(
                    DBEntity(
                        id=str(uuid.uuid4()),
                        notebook_id=notebook_id,
                        work_id=w.id,
                        name=author,
                        canonical_name=author.lower().strip(),
                        entity_type="author",
                    )
                )
            db.add(
                DBGraphEdge(
                    id=str(uuid.uuid4()),
                    notebook_id=notebook_id,
                    source_id=p_node,
                    target_id=a_id,
                    relation_type="authored_by",
                    weight=1.0,
                )
            )
            edges.append({"source": p_node, "target": a_id, "relation": "authored_by", "weight": 1.0})

        text_blob = f"{w.title}\n{w.abstract_text or ''}\n{(w.full_text or '')[:4000]}"
        for etype, patterns, rel in (
            ("algorithm", _ALGORITHM_PATTERNS, "uses_method"),
            ("dataset", _DATASET_PATTERNS, "uses_dataset"),
            ("metric", _METRIC_PATTERNS, "evaluates_with"),
        ):
            for name, quote in _extract_entities_from_text(text_blob, patterns):
                e_id = f"{etype}:{name}"
                if e_id not in nodes:
                    nodes[e_id] = {"id": e_id, "label": name, "type": etype, "quote": quote}
                db.add(
                    DBEntity(
                        id=str(uuid.uuid4()),
                        notebook_id=notebook_id,
                        work_id=w.id,
                        name=name,
                        canonical_name=name,
                        entity_type=etype,
                        supporting_quote=quote,
                    )
                )
                db.add(
                    DBGraphEdge(
                        id=str(uuid.uuid4()),
                        notebook_id=notebook_id,
                        source_id=p_node,
                        target_id=e_id,
                        relation_type=rel,
                        weight=1.0,
                    )
                )
                edges.append({"source": p_node, "target": e_id, "relation": rel, "weight": 1.0})

    co_cited = [
        {"openalex_id": ref_id, "citing_work_ids": citing_ids, "count": len(citing_ids)}
        for ref_id, citing_ids in ref_to_citing.items()
        if len(citing_ids) >= 2
    ]
    co_cited.sort(key=lambda x: x["count"], reverse=True)

    pagerank = nx.pagerank(cite_graph) if cite_graph.number_of_edges() > 0 else {n: round(1.0 / max(1, len(works)), 4) for n in cite_graph.nodes}
    for nid, pr in pagerank.items():
        if nid in nodes:
            nodes[nid]["influence_score"] = round(float(pr), 4)

    db.commit()

    return {
        "knowledge_graph": {
            "nodes": list(nodes.values()),
            "edges": edges,
        },
        "citation_network": {
            "internal_citation_edges": [e for e in edges if e["relation"] == "cites"],
            "commonly_cited_refs": co_cited[:10],
            "influential_works": sorted(
                [n for n in nodes.values() if n["type"] == "paper"],
                key=lambda x: (x.get("influence_score", 0.0), x.get("cited_by_count", 0)),
                reverse=True,
            )[:10],
        },
    }


def build_evolution_timeline(works: List[DBCandidateWork]) -> Dict[str, Any]:
    by_year: Dict[str, List[DBCandidateWork]] = defaultdict(list)
    for w in works:
        yr = str(w.year or "").strip()[:4]
        if yr.isdigit():
            by_year[yr].append(w)

    years_sorted = sorted(by_year.keys())
    buckets = []
    early_methods: Counter[str] = Counter()
    recent_methods: Counter[str] = Counter()
    mid_idx = max(1, len(years_sorted) // 2)
    recent_cutoff = set(years_sorted[mid_idx:])

    for yr in years_sorted:
        yr_works = by_year[yr]
        method_counts: Counter[str] = Counter()
        for w in yr_works:
            blob = f"{w.title} {w.abstract_text or ''}".lower()
            for alg in _ALGORITHM_PATTERNS:
                if re.search(rf"\b{re.escape(alg)}\b", blob):
                    method_counts[alg] += 1
                    if yr in recent_cutoff:
                        recent_methods[alg] += 1
                    else:
                        early_methods[alg] += 1

        buckets.append(
            {
                "year": yr,
                "paper_count": len(yr_works),
                "top_methods": [m for m, _ in method_counts.most_common(4)],
                "sample_titles": [w.title for w in yr_works[:3]],
            }
        )

    emerging = [m for m, c in recent_methods.items() if c > early_methods.get(m, 0)][:5]
    declining = [m for m, c in early_methods.items() if c > recent_methods.get(m, 0)][:5]

    return {
        "disclaimer": f"Based on {len(works)} retrieved publications in this notebook (not an exhaustive global census).",
        "buckets": buckets,
        "emerging_approaches": emerging,
        "declining_approaches": declining,
    }


def build_comparison_matrix(
    works: List[DBCandidateWork],
    comparisons: List[DBWorkComparison],
    reliability_map: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    comp_by_work = {c.work_id: c for c in comparisons}
    rows: List[Dict[str, Any]] = []

    for w in works[:20]:
        text = f"{w.abstract_text or ''}\n{(w.full_text or '')[:6000]}"
        comp = comp_by_work.get(w.id)

        obj_val, obj_q = _extract_sentence_matching(text, ("propose", "aim", "investigate", "present", "address", "objective"))
        lim_val, lim_q = _extract_sentence_matching(text, ("limitation", "however", "drawback", "challenge", "future work", "fail"))
        find_val, find_q = _extract_sentence_matching(text, ("achieve", "outperform", "result", "accuracy", "recall", "f1", "demonstrate"))

        algs = [name for name, _ in _extract_entities_from_text(text, _ALGORITHM_PATTERNS)]
        datasets = [name for name, _ in _extract_entities_from_text(text, _DATASET_PATTERNS)]
        metrics = [name for name, _ in _extract_entities_from_text(text, _METRIC_PATTERNS)]
        ds_size = _extract_dataset_size(text)

        method_val = comp.method_summary if comp and comp.method_summary else (", ".join(algs[:4]) or "not reported")
        dataset_val = ", ".join(datasets[:3]) if datasets else (comp.data_summary if comp and comp.data_summary else "not reported")
        if ds_size and dataset_val != "not reported":
            dataset_val = f"{dataset_val} ({ds_size})"

        if find_val != "not reported":
            iv = IntegrityEngine.verify_claim_against_passage(find_val, text, quoted_span=find_q)
            verified_findings = iv.verdict in ("SUPPORTED", "PARTIAL")
        else:
            verified_findings = False

        rel = reliability_map.get(w.id, {})
        rows.append(
            {
                "work_id": w.id,
                "title": w.title,
                "year": w.year or "not reported",
                "venue": w.venue or "not reported",
                "url": w.url or "",
                "objective": {"value": obj_val, "quote": obj_q},
                "method": {"value": method_val, "quote": comp.supporting_quote if comp else ""},
                "dataset_and_size": {"value": dataset_val, "quote": ""},
                "algorithms": {"value": ", ".join(algs[:5]) or "not reported", "quote": ""},
                "metrics": {"value": ", ".join(metrics[:5]) or "not reported", "quote": ""},
                "limitations": {"value": lim_val, "quote": lim_q},
                "findings": {"value": find_val, "quote": find_q, "verified": verified_findings},
                "reliability_score": rel.get("reliability_score", 0.0),
                "is_retracted": rel.get("is_retracted", False),
            }
        )
    return rows


async def build_notebook_discovery(notebook_id: str, db: Session) -> Dict[str, Any]:
    works = (
        db.query(DBCandidateWork)
        .filter(DBCandidateWork.notebook_id == notebook_id)
        .order_by(DBCandidateWork.is_top_10.desc(), DBCandidateWork.rerank_score.desc(), DBCandidateWork.similarity_score.desc())
        .limit(20)
        .all()
    )
    comparisons = db.query(DBWorkComparison).filter(DBWorkComparison.notebook_id == notebook_id).all()

    oa_map = await fetch_openalex_work_metadata(works)
    reliability_list = [compute_source_reliability(w, oa_map.get(w.id)) for w in works]
    reliability_map = {r["work_id"]: r for r in reliability_list}
    retraction_alerts = [r for r in reliability_list if r["is_retracted"]]

    graph_bundle = _build_citation_and_knowledge_graph(notebook_id, works, oa_map, db)
    timeline = build_evolution_timeline(works)
    matrix = build_comparison_matrix(works, comparisons, reliability_map)

    return {
        "notebook_id": notebook_id,
        "work_count": len(works),
        "knowledge_graph": graph_bundle["knowledge_graph"],
        "citation_network": graph_bundle["citation_network"],
        "timeline": timeline,
        "comparison_matrix": matrix,
        "reliability_report": reliability_list,
        "retraction_alerts": retraction_alerts,
    }
