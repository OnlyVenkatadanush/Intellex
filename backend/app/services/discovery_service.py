import math
import re
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
import networkx as nx
import numpy as np
import structlog
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.infrastructure.db.models import (
    DBCandidateWork,
    DBClaim,
    DBEntity,
    DBGraphEdge,
    DBNotebook,
    DBWorkComparison,
)
from backend.app.infrastructure.llm.manager import LLMManager
from backend.app.services.integrity_engine import IntegrityEngine

logger = structlog.get_logger(__name__)

_ENTITY_ALIASES = {
    "bge-small-en-v1.5": "BGE-Small",
    "bge-small": "BGE-Small",
    "ms-marco-minilm-l-6-v2": "MS-MARCO MiniLM",
    "minilm": "MiniLM",
    "retrieval-augmented generation": "RAG",
    "retrieval augmented generation": "RAG",
    "pubmedqa": "PubMedQA",
    "mimic-iv": "MIMIC-IV",
    "mimic-iii": "MIMIC-III",
    "auroc": "AUROC",
    "roc-auc": "AUROC",
    "recall@10": "Recall@10",
    "ndcg": "nDCG",
}

_CONTEXT_ALGORITHM_RE = re.compile(
    r"\b(?:cross-encoder|bi-encoder|colbert|transformer|bert|roberta|deberta|xgboost|lightgbm|graph neural network|random forest|bm25|bge-small|minilm)\b",
    re.IGNORECASE,
)
_CONTEXT_DATASET_RE = re.compile(
    r"\b(?:on|using|over|dataset|benchmark)\s+([A-Z][A-Za-z0-9\-]{2,24}(?:\s+[A-Z0-9][A-Za-z0-9\-]{1,15})?)"
)
_CONTEXT_METRIC_RE = re.compile(
    r"\b(?:recall@\d+|ndcg(?:@\d+)?|auroc|auprc|f1(?:-score)?|accuracy|precision|recall|mrr|bleu|rouge)\b",
    re.IGNORECASE,
)


def _canonicalize_entity(name: str) -> str:
    cleaned = re.sub(r"\s+", " ", (name or "").strip())
    return _ENTITY_ALIASES.get(cleaned.lower(), cleaned)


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


async def fetch_openalex_work_metadata(works: List[DBCandidateWork]) -> Dict[str, Any]:
    results: Dict[str, Dict[str, Any]] = {}
    forward_citations: List[Dict[str, Any]] = []
    ref_titles: Dict[str, str] = {}

    if settings.ENVIRONMENT.lower() == "test" or not works:
        return {"by_work": results, "forward_citations": forward_citations, "ref_titles": ref_titles}

    doi_to_work: Dict[str, DBCandidateWork] = {}
    for w in works[:20]:
        if w.doi:
            clean_doi = w.doi.replace("https://doi.org/", "").strip().lower()
            doi_to_work[clean_doi] = w

    base_params: Dict[str, Any] = {
        "select": "id,doi,title,publication_year,cited_by_count,is_retracted,type,primary_location,referenced_works",
        "mailto": settings.POLITE_EMAIL,
    }
    if settings.OPENALEX_API_KEY:
        base_params["api_key"] = settings.OPENALEX_API_KEY

    async with httpx.AsyncClient(timeout=8.0) as client:
        # 1. Batched DOI lookup (single request for up to 20 DOIs)
        dois = list(doi_to_work.keys())
        if dois:
            try:
                params = {**base_params, "filter": "doi:" + "|".join(dois[:20]), "per-page": 25}
                res = await client.get("https://api.openalex.org/works", params=params)
                if res.status_code == 200:
                    for item in res.json().get("results") or []:
                        item_doi = (item.get("doi") or "").replace("https://doi.org/", "").strip().lower()
                        if item_doi in doi_to_work:
                            results[doi_to_work[item_doi].id] = item
            except Exception as exc:
                logger.debug("openalex_batch_doi_failed", error=str(exc))

        # 2. Forward citations for top 5 matched OpenAlex works (single batched call)
        oa_ids = [
            item["id"].split("/")[-1]
            for item in list(results.values())[:5]
            if item.get("id")
        ]
        if oa_ids:
            try:
                f_params = {
                    "filter": "cites:" + "|".join(oa_ids),
                    "select": "id,doi,title,publication_year,cited_by_count",
                    "sort": "cited_by_count:desc",
                    "per-page": 10,
                    "mailto": settings.POLITE_EMAIL,
                }
                if settings.OPENALEX_API_KEY:
                    f_params["api_key"] = settings.OPENALEX_API_KEY
                f_res = await client.get("https://api.openalex.org/works", params=f_params)
                if f_res.status_code == 200:
                    for fc in f_res.json().get("results") or []:
                        forward_citations.append(
                            {
                                "openalex_id": fc.get("id", ""),
                                "title": fc.get("title") or "Untitled citing paper",
                                "year": str(fc.get("publication_year") or ""),
                                "cited_by_count": int(fc.get("cited_by_count") or 0),
                                "doi": fc.get("doi") or "",
                            }
                        )
            except Exception as exc:
                logger.debug("openalex_forward_cites_failed", error=str(exc))

        # 3. Batch-resolve titles for top shared referenced works
        ref_counter: Counter[str] = Counter()
        for item in results.values():
            for ref in (item.get("referenced_works") or [])[:40]:
                ref_counter[ref] += 1
        top_shared_refs = [r.split("/")[-1] for r, c in ref_counter.most_common(10) if c >= 2]
        if top_shared_refs:
            try:
                r_params = {
                    "filter": "ids.openalex:" + "|".join(top_shared_refs),
                    "select": "id,title,publication_year",
                    "per-page": 10,
                    "mailto": settings.POLITE_EMAIL,
                }
                if settings.OPENALEX_API_KEY:
                    r_params["api_key"] = settings.OPENALEX_API_KEY
                r_res = await client.get("https://api.openalex.org/works", params=r_params)
                if r_res.status_code == 200:
                    for rw in r_res.json().get("results") or []:
                        if rw.get("id") and rw.get("title"):
                            ref_titles[rw["id"]] = f"{rw['title']} ({rw.get('publication_year') or 'n.d.'})"
            except Exception as exc:
                logger.debug("openalex_ref_titles_failed", error=str(exc))

    return {"by_work": results, "forward_citations": forward_citations, "ref_titles": ref_titles}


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


async def _extract_structured_paper_fields(work: DBCandidateWork) -> Dict[str, Any]:
    text = f"{work.abstract_text or ''}\n{(work.full_text or '')[:5000]}".strip()
    if settings.ENVIRONMENT.lower() != "test" and text:
        try:
            provider = LLMManager.get_provider()
            prompt = (
                "Extract structured fields from this paper text. Return ONLY JSON with keys: "
                "objective, method, dataset_and_size, algorithms (list of {name, quote}), "
                "metrics (list of {name, quote}), limitations, findings, findings_quote, objective_quote, limitations_quote. "
                "Every quote MUST be copied verbatim from the text. Use 'not reported' when absent.\n\n"
                f"Title: {work.title}\nText:\n{text[:3500]}"
            )
            data = await provider.generate_json(prompt, "Extract strictly from provided text. Never invent facts.")
            if isinstance(data, dict) and data.get("objective"):
                return data
        except Exception:
            pass

    obj_val, obj_q = _extract_sentence_matching(text, ("propose", "aim", "investigate", "present", "objective"))
    lim_val, lim_q = _extract_sentence_matching(text, ("limitation", "however", "drawback", "challenge", "future work"))
    find_val, find_q = _extract_sentence_matching(text, ("achieve", "outperform", "result", "accuracy", "recall", "f1", "auroc"))

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    algs = []
    for m in _CONTEXT_ALGORITHM_RE.finditer(text):
        canon = _canonicalize_entity(m.group(0))
        quote = next((s for s in sentences if m.group(0).lower() in s.lower()), "")
        if quote and not any(a["name"] == canon for a in algs):
            algs.append({"name": canon, "quote": quote[:280]})

    datasets = []
    for m in _CONTEXT_DATASET_RE.finditer(text):
        canon = _canonicalize_entity(m.group(1))
        quote = next((s for s in sentences if m.group(1).lower() in s.lower()), "")
        if quote and len(canon) >= 3 and not any(d["name"] == canon for d in datasets):
            datasets.append({"name": canon, "quote": quote[:280]})

    metrics = []
    for m in _CONTEXT_METRIC_RE.finditer(text):
        canon = _canonicalize_entity(m.group(0))
        quote = next((s for s in sentences if m.group(0).lower() in s.lower()), "")
        if quote and not any(x["name"] == canon for x in metrics):
            metrics.append({"name": canon, "quote": quote[:280]})

    ds_size = _extract_dataset_size(text)
    ds_val = ", ".join(d["name"] for d in datasets[:3]) if datasets else "not reported"
    if ds_size and ds_val != "not reported":
        ds_val = f"{ds_val} ({ds_size})"

    return {
        "objective": obj_val,
        "objective_quote": obj_q,
        "method": ", ".join(a["name"] for a in algs[:4]) or "not reported",
        "dataset_and_size": ds_val,
        "dataset_quote": datasets[0]["quote"] if datasets else "",
        "algorithms": algs[:5],
        "metrics": metrics[:5],
        "limitations": lim_val,
        "limitations_quote": lim_q,
        "findings": find_val,
        "findings_quote": find_q,
    }


def _cluster_works_tfidf(works: List[DBCandidateWork]) -> Dict[str, int]:
    if len(works) < 4:
        return {w.id: 0 for w in works}

    docs = [re.findall(r"[a-z]{3,}", f"{w.title} {w.abstract_text or ''}".lower()) for w in works]
    vocab_counts = Counter(t for doc in docs for t in set(doc))
    vocab = [t for t, c in vocab_counts.items() if c >= 1][:200]
    if not vocab:
        return {w.id: 0 for w in works}

    v_idx = {t: i for i, t in enumerate(vocab)}
    n_docs = len(docs)
    mat = np.zeros((n_docs, len(vocab)), dtype=np.float64)
    for r, doc in enumerate(docs):
        tf = Counter(doc)
        for t, cnt in tf.items():
            if t in v_idx:
                idf = math.log((1 + n_docs) / (1 + vocab_counts[t])) + 1.0
                mat[r, v_idx[t]] = cnt * idf
        norm = np.linalg.norm(mat[r])
        if norm > 0:
            mat[r] /= norm

    k = min(3, n_docs)
    rng = np.random.default_rng(42)
    centroids = mat[rng.choice(n_docs, size=k, replace=False)].copy()
    labels = np.zeros(n_docs, dtype=int)
    for _ in range(10):
        sims = mat @ centroids.T
        labels = np.argmax(sims, axis=1)
        for c in range(k):
            members = mat[labels == c]
            if len(members) > 0:
                mean_v = members.mean(axis=0)
                nrm = np.linalg.norm(mean_v)
                centroids[c] = mean_v / nrm if nrm > 0 else mean_v

    return {works[i].id: int(labels[i]) for i in range(n_docs)}


def build_evolution_timeline(works: List[DBCandidateWork], extracted_map: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    cluster_map = _cluster_works_tfidf(works)
    by_year: Dict[str, List[DBCandidateWork]] = defaultdict(list)
    for w in works:
        yr = str(w.year or "").strip()[:4]
        if yr.isdigit():
            by_year[yr].append(w)

    years_sorted = sorted(by_year.keys())
    buckets = []
    yearly_shares: Dict[str, Dict[str, float]] = {}

    for yr in years_sorted:
        yr_works = by_year[yr]
        total_yr = max(1, len(yr_works))
        method_counts: Counter[str] = Counter()
        cluster_counts: Counter[int] = Counter()
        for w in yr_works:
            cluster_counts[cluster_map.get(w.id, 0)] += 1
            for alg in extracted_map.get(w.id, {}).get("algorithms", []):
                name = alg["name"] if isinstance(alg, dict) else str(alg)
                method_counts[name] += 1

        yearly_shares[yr] = {m: c / total_yr for m, c in method_counts.items()}
        buckets.append(
            {
                "year": yr,
                "paper_count": len(yr_works),
                "top_methods": [m for m, _ in method_counts.most_common(4)],
                "cluster_distribution": {f"Cluster {k + 1}": v for k, v in cluster_counts.items()},
                "sample_titles": [w.title for w in yr_works[:3]],
            }
        )

    emerging: List[str] = []
    declining: List[str] = []
    if len(years_sorted) >= 2:
        mid = len(years_sorted) // 2
        early_yrs = years_sorted[:mid]
        recent_yrs = years_sorted[mid:]
        all_methods = {m for yr in years_sorted for m in yearly_shares[yr]}
        for m in all_methods:
            early_avg = sum(yearly_shares[y].get(m, 0.0) for y in early_yrs) / max(1, len(early_yrs))
            recent_avg = sum(yearly_shares[y].get(m, 0.0) for y in recent_yrs) / max(1, len(recent_yrs))
            if recent_avg - early_avg >= 0.15:
                emerging.append(m)
            elif early_avg - recent_avg >= 0.15:
                declining.append(m)

    return {
        "disclaimer": (
            f"Normalized yearly share across {len(works)} retrieved publications "
            "(not an exhaustive global census)."
        ),
        "buckets": buckets,
        "emerging_approaches": sorted(emerging)[:5],
        "declining_approaches": sorted(declining)[:5],
    }


async def build_notebook_discovery(notebook_id: str, db: Session) -> Dict[str, Any]:
    works = (
        db.query(DBCandidateWork)
        .filter(DBCandidateWork.notebook_id == notebook_id)
        .order_by(DBCandidateWork.is_top_10.desc(), DBCandidateWork.rerank_score.desc(), DBCandidateWork.similarity_score.desc())
        .limit(20)
        .all()
    )
    comparisons = db.query(DBWorkComparison).filter(DBWorkComparison.notebook_id == notebook_id).all()
    comp_by_work = {c.work_id: c for c in comparisons}

    oa_bundle = await fetch_openalex_work_metadata(works)
    oa_map = oa_bundle["by_work"]
    ref_titles = oa_bundle["ref_titles"]
    forward_citations = oa_bundle["forward_citations"]

    reliability_list = [compute_source_reliability(w, oa_map.get(w.id)) for w in works]
    reliability_map = {r["work_id"]: r for r in reliability_list}
    retraction_alerts = [r for r in reliability_list if r["is_retracted"]]

    db.query(DBEntity).filter(DBEntity.notebook_id == notebook_id).delete()
    db.query(DBGraphEdge).filter(DBGraphEdge.notebook_id == notebook_id).delete()
    db.query(DBClaim).filter(DBClaim.notebook_id == notebook_id, DBClaim.claim_type == "matrix_finding").delete()

    extracted_map: Dict[str, Dict[str, Any]] = {}
    matrix_rows: List[Dict[str, Any]] = []
    nodes: Dict[str, Dict[str, Any]] = {}
    edges: List[Dict[str, Any]] = []
    cite_graph = nx.DiGraph()
    oa_id_to_work: Dict[str, DBCandidateWork] = {}
    ref_to_citing: Dict[str, List[str]] = defaultdict(list)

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

    for w in works:
        p_node = f"paper:{w.id}"
        oa = oa_map.get(w.id, {})
        for ref_oa_id in (oa.get("referenced_works") or [])[:40]:
            ref_to_citing[ref_oa_id].append(w.id)
            target_w = oa_id_to_work.get(ref_oa_id)
            if target_w and target_w.id != w.id:
                t_node = f"paper:{target_w.id}"
                cite_graph.add_edge(p_node, t_node)
                db.add(DBGraphEdge(id=str(uuid.uuid4()), notebook_id=notebook_id, source_id=p_node, target_id=t_node, relation_type="cites", weight=1.0))
                edges.append({"source": p_node, "target": t_node, "relation": "cites", "weight": 1.0})

        for author in (w.authors or [])[:3]:
            a_id = f"author:{author.lower().strip()}"
            if a_id not in nodes:
                nodes[a_id] = {"id": a_id, "label": author, "type": "author"}
                db.add(DBEntity(id=str(uuid.uuid4()), notebook_id=notebook_id, work_id=w.id, name=author, canonical_name=author.lower().strip(), entity_type="author"))
            db.add(DBGraphEdge(id=str(uuid.uuid4()), notebook_id=notebook_id, source_id=p_node, target_id=a_id, relation_type="authored_by", weight=1.0))
            edges.append({"source": p_node, "target": a_id, "relation": "authored_by", "weight": 1.0})

        fields = await _extract_structured_paper_fields(w)
        extracted_map[w.id] = fields
        source_text = f"{w.abstract_text or ''}\n{(w.full_text or '')[:5000]}"

        for etype, rel, items in (
            ("algorithm", "uses_method", fields.get("algorithms", [])),
            ("metric", "evaluates_with", fields.get("metrics", [])),
        ):
            for item in items:
                raw_name = item["name"] if isinstance(item, dict) else str(item)
                quote = item.get("quote", "") if isinstance(item, dict) else ""
                v_ok, _ = IntegrityEngine.check_verbatim(raw_name, source_text, quoted_span=quote or None)
                if quote and not v_ok:
                    continue
                canon = _canonicalize_entity(raw_name)
                e_id = f"{etype}:{canon.lower()}"
                if e_id not in nodes:
                    nodes[e_id] = {"id": e_id, "label": canon, "type": etype, "quote": quote}
                db.add(DBEntity(id=str(uuid.uuid4()), notebook_id=notebook_id, work_id=w.id, name=canon, canonical_name=canon.lower(), entity_type=etype, supporting_quote=quote))
                db.add(DBGraphEdge(id=str(uuid.uuid4()), notebook_id=notebook_id, source_id=p_node, target_id=e_id, relation_type=rel, weight=1.0))
                edges.append({"source": p_node, "target": e_id, "relation": rel, "weight": 1.0})

        comp = comp_by_work.get(w.id)
        find_val = fields.get("findings", "not reported")
        find_q = fields.get("findings_quote", "")
        verified_findings = False
        if find_val != "not reported" and find_q:
            iv = IntegrityEngine.verify_claim_against_passage(find_val, source_text, quoted_span=find_q)
            verified_findings = iv.verdict == "SUPPORTED" and iv.verbatim_match
            IntegrityEngine.persist_claim_evidence(
                db=db,
                notebook_id=notebook_id,
                claim_text=find_val,
                claim_type="matrix_finding",
                verdict=iv,
                work_id=w.id,
            )

        rel = reliability_map.get(w.id, {})
        alg_names = [a["name"] if isinstance(a, dict) else str(a) for a in fields.get("algorithms", [])]
        met_names = [m["name"] if isinstance(m, dict) else str(m) for m in fields.get("metrics", [])]
        matrix_rows.append(
            {
                "work_id": w.id,
                "title": w.title,
                "year": w.year or "not reported",
                "venue": w.venue or "not reported",
                "url": w.url or "",
                "objective": {"value": fields.get("objective", "not reported"), "quote": fields.get("objective_quote", "")},
                "method": {"value": fields.get("method", "not reported"), "quote": comp.cited_quote if comp else ""},
                "dataset_and_size": {"value": fields.get("dataset_and_size", "not reported"), "quote": fields.get("dataset_quote", "")},
                "algorithms": {"value": ", ".join(alg_names) or "not reported", "quote": fields.get("algorithms", [{}])[0].get("quote", "") if fields.get("algorithms") and isinstance(fields["algorithms"][0], dict) else ""},
                "metrics": {"value": ", ".join(met_names) or "not reported", "quote": fields.get("metrics", [{}])[0].get("quote", "") if fields.get("metrics") and isinstance(fields["metrics"][0], dict) else ""},
                "limitations": {"value": fields.get("limitations", "not reported"), "quote": fields.get("limitations_quote", "")},
                "findings": {"value": find_val, "quote": find_q, "verified": verified_findings},
                "reliability_score": rel.get("reliability_score", 0.0),
                "is_retracted": rel.get("is_retracted", False),
            }
        )

    pagerank = nx.pagerank(cite_graph) if cite_graph.number_of_edges() > 0 else {n: round(1.0 / max(1, len(works)), 4) for n in cite_graph.nodes}
    for nid, pr in pagerank.items():
        if nid in nodes:
            nodes[nid]["influence_score"] = round(float(pr), 4)

    bibliographic_coupling = [
        {
            "openalex_id": ref_id,
            "title": ref_titles.get(ref_id, ref_id.split("/")[-1]),
            "citing_work_ids": citing_ids,
            "count": len(citing_ids),
            "relation": "bibliographic_coupling",
        }
        for ref_id, citing_ids in ref_to_citing.items()
        if len(citing_ids) >= 2
    ]
    bibliographic_coupling.sort(key=lambda x: x["count"], reverse=True)

    timeline = build_evolution_timeline(works, extracted_map)
    bundle = {
        "notebook_id": notebook_id,
        "work_count": len(works),
        "knowledge_graph": {"nodes": list(nodes.values()), "edges": edges},
        "citation_network": {
            "internal_citation_edges": [e for e in edges if e["relation"] == "cites"],
            "commonly_cited_refs": bibliographic_coupling[:10],
            "forward_citations": forward_citations[:10],
            "influential_works": sorted(
                [n for n in nodes.values() if n["type"] == "paper"],
                key=lambda x: (x.get("influence_score", 0.0), x.get("cited_by_count", 0)),
                reverse=True,
            )[:10],
        },
        "timeline": timeline,
        "comparison_matrix": matrix_rows,
        "reliability_report": reliability_list,
        "retraction_alerts": retraction_alerts,
    }

    nb = db.query(DBNotebook).filter(DBNotebook.id == notebook_id).first()
    if nb:
        nb.discovery_cache = bundle
    db.commit()
    return bundle
