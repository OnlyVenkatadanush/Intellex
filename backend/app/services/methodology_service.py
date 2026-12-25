import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.app.infrastructure.db.models import (
    DBCandidateWork,
    DBIdeaSpec,
    DBNotebookPDF,
    DBResearchGap,
    DBWorkPassage,
)
from backend.app.services.discovery_service import build_comparison_matrix, compute_source_reliability
from backend.app.infrastructure.db.models import DBWorkComparison

_GAP_CATEGORY_RULES = [
    ("Dataset", ("dataset", "data", "sample", "cohort", "benchmark", "corpus", "annotation", "label")),
    ("Scalability", ("scale", "latency", "memory", "compute", "throughput", "runtime", "efficient")),
    ("Evaluation", ("metric", "evaluat", "ablation", "baseline", "validation", "benchmarking")),
    ("Domain", ("domain", "clinical", "biomedical", "generaliz", "cross-domain", "transfer")),
    ("Temporal", ("recent", "outdated", "temporal", "2024", "2025", "2026", "drift")),
    ("Performance", ("accuracy", "recall", "precision", "f1", "error", "performance", "hallucinat")),
    ("Methodological", ("method", "architect", "algorithm", "model", "training", "optimization")),
]

_CRITIC_RULES = [
    {
        "id": "modality_cnn_tabular",
        "title": "CNN on Tabular Data Mismatch",
        "method_kw": ("cnn", "convolutional"),
        "data_kw": ("tabular", "ehr", "csv", "structured", "mimic", "clinical table"),
        "severity": "high",
        "message": "Convolutional layers assume spatial/translation-invariant structure that tabular features lack.",
        "alternative": "Consider gradient-boosted trees (XGBoost/LightGBM), TabNet, or FT-Transformer baselines.",
    },
    {
        "id": "leakage_random_split_temporal",
        "title": "Temporal / Patient Leakage Risk",
        "method_kw": ("random split", "k-fold", "cross-validation"),
        "data_kw": ("time-series", "temporal", "longitudinal", "patient", "clinical", "sepsis", "mimic"),
        "severity": "high",
        "message": "Random splits on longitudinal or patient-level records can leak future/patient-specific signal across folds.",
        "alternative": "Use patient-grouped or strictly forward temporal splits.",
    },
    {
        "id": "accuracy_on_imbalanced",
        "title": "Accuracy Metric on Imbalanced Data",
        "method_kw": ("accuracy",),
        "data_kw": ("imbalance", "rare", "sepsis", "fraud", "anomaly", "detection"),
        "severity": "medium",
        "message": "Plain accuracy is misleading under class imbalance.",
        "alternative": "Report AUROC, AUPRC (PR-AUC), F1, and calibration (ECE/Brier).",
    },
    {
        "id": "rag_without_reranker_or_verification",
        "title": "Unverified Single-Stage RAG",
        "method_kw": ("rag", "retrieval-augmented"),
        "data_kw": ("scientific", "medical", "citation", "claim", "fact"),
        "severity": "medium",
        "message": "Dense retrieval alone can surface topically similar but non-entailing chunks.",
        "alternative": "Pair bi-encoder retrieval with cross-encoder reranking and claim-passage entailment checks.",
    },
]


def classify_and_score_gaps(
    notebook_id: str,
    gaps: List[DBResearchGap],
    works: List[DBCandidateWork],
) -> List[Dict[str, Any]]:
    work_map = {w.id: w for w in works}
    current_year = datetime.now(timezone.utc).year
    scored: List[Dict[str, Any]] = []

    for g in gaps:
        blob = f"{g.title} {g.description} {g.cited_quote or ''}".lower()
        gap_type = "Methodological"
        for label, kws in _GAP_CATEGORY_RULES:
            if any(k in blob for k in kws):
                gap_type = label
                break

        supp_ids = g.supporting_work_ids or []
        supp_works = [work_map[wid] for wid in supp_ids if wid in work_map]
        years = []
        providers = set()
        for sw in supp_works:
            providers.add(sw.source_provider)
            yr_str = str(sw.year or "")[:4]
            if yr_str.isdigit():
                years.append(int(yr_str))

        avg_age = sum(max(0, current_year - y) for y in years) / max(1, len(years)) if years else 5.0
        recency_score = round(max(0.1, min(1.0, 1.0 - (avg_age / 10.0))), 3)
        diversity_score = round(min(1.0, len(providers) / 3.0), 3) if providers else 0.2
        support_count = len(supp_works)
        contradict_count = 0
        for w in works:
            if w.id in supp_ids:
                continue
            abs_low = (w.abstract_text or "").lower()
            if g.title.lower()[:25] in abs_low and any(neg in abs_low for neg in ("already solved", "outperform", "state-of-the-art")):
                contradict_count += 1

        confidence = round(
            min(
                1.0,
                (0.45 * min(1.0, support_count / 3.0))
                + (0.30 * recency_score)
                + (0.25 * diversity_score)
                - (0.15 * min(2, contradict_count)),
            ),
            3,
        )

        scored.append(
            {
                "id": g.id,
                "title": g.title,
                "gap_type": gap_type,
                "description": g.description,
                "cited_quote": g.cited_quote or "",
                "source_scope": g.source_scope,
                "supporting_count": support_count,
                "contradicting_count": contradict_count,
                "recency_score": recency_score,
                "source_diversity": diversity_score,
                "confidence": max(0.0, confidence),
                "evidence_status": (
                    "evidence_backed_gap"
                    if support_count > 0 and g.verified
                    else "no_evidence_found_in_searched_sources"
                ),
            }
        )
    return scored


def build_novelty_assessment(
    spec: DBIdeaSpec | None,
    works: List[DBCandidateWork],
) -> Dict[str, Any]:
    components = {
        "Problem": spec.problem if spec else "",
        "Method": spec.method if spec else "",
        "Data": spec.data if spec else "",
        "Domain": spec.domain if spec else "",
    }
    component_rows = []
    challenging_papers = []

    for comp_name, comp_text in components.items():
        tokens = {t for t in re.findall(r"[a-z0-9]{4,}", (comp_text or "").lower())}
        best_score = 0.0
        best_work = None
        best_quote = ""

        for w in works[:15]:
            w_text = f"{w.title} {w.abstract_text or ''}"
            w_tokens = {t for t in re.findall(r"[a-z0-9]{4,}", w_text.lower())}
            if not tokens or not w_tokens:
                continue
            overlap = len(tokens & w_tokens) / max(1, len(tokens))
            if overlap > best_score:
                best_score = overlap
                best_work = w
                sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", w.abstract_text or "") if s.strip()]
                best_quote = sentences[0][:260] if sentences else w.title

        component_rows.append(
            {
                "component": comp_name,
                "user_text": comp_text or "not specified",
                "overlap_score": round(best_score, 3),
                "status": (
                    "high_overlap"
                    if best_score >= 0.45
                    else "partial_overlap"
                    if best_score >= 0.2
                    else "no_close_match_in_retrieved"
                ),
                "closest_paper_title": best_work.title if best_work else "None in retrieved corpus",
                "supporting_quote": best_quote,
            }
        )
        if best_work and best_score >= 0.35:
            challenging_papers.append(
                {
                    "component": comp_name,
                    "title": best_work.title,
                    "year": best_work.year or "",
                    "overlap_score": round(best_score, 3),
                    "quote": best_quote,
                }
            )

    return {
        "disclaimer": (
            "Novelty assessment reflects only the retrieved works in this notebook. "
            "Low overlap means no close match was found in the searched sources — not proven global novelty."
        ),
        "components": component_rows,
        "challenging_works": challenging_papers,
        "differentiation_experiments": [
            "Run head-to-head ablation against the closest retrieved baseline on the exact same dataset split.",
            "Report statistical significance (paired bootstrap or McNemar test) over multiple random seeds.",
            "Evaluate out-of-domain generalization where prior works reported limitations.",
        ],
    }


def build_methodology_assistant(
    spec: DBIdeaSpec | None,
    works: List[DBCandidateWork],
    comparisons: List[DBWorkComparison],
    pdfs: List[DBNotebookPDF],
    passages: List[DBWorkPassage],
) -> Dict[str, Any]:
    rel_map = {w.id: compute_source_reliability(w) for w in works}
    matrix = build_comparison_matrix(works, comparisons, rel_map)

    alg_counts: Counter[str] = Counter()
    metric_counts: Counter[str] = Counter()
    for row in matrix:
        for a in row["algorithms"]["value"].split(","):
            a = a.strip()
            if a and a != "not reported":
                alg_counts[a] += 1
        for m in row["metrics"]["value"].split(","):
            m = m.strip()
            if m and m != "not reported":
                metric_counts[m] += 1

    total_w = max(1, len(matrix))
    top_algs = [f"{k} ({v}/{total_w} works)" for k, v in alg_counts.most_common(5)]
    top_metrics = [f"{k} ({v}/{total_w} works)" for k, v in metric_counts.most_common(5)]

    method_blob = f"{spec.method if spec else ''} {spec.problem if spec else ''}".lower()
    data_blob = f"{spec.data if spec else ''} {spec.domain if spec else ''}".lower()
    critic_flags = []
    for rule in _CRITIC_RULES:
        if any(mk in method_blob for mk in rule["method_kw"]) and any(dk in data_blob for dk in rule["data_kw"]):
            critic_flags.append(
                {
                    "id": rule["id"],
                    "title": rule["title"],
                    "severity": rule["severity"],
                    "message": rule["message"],
                    "alternative": rule["alternative"],
                }
            )

    experiment_plan = [
        {"experiment": "Baseline Model", "purpose": f"Establish reference using {', '.join([k for k, _ in alg_counts.most_common(2)]) or 'published baseline'}"},
        {"experiment": "Proposed Method", "purpose": f"Evaluate {(spec.method[:80] if spec and spec.method else 'proposed architecture')}"},
        {"experiment": "Ablation Study", "purpose": "Measure individual contribution of each proposed component"},
        {"experiment": "Hyperparameter Sensitivity", "purpose": "Verify stability across learning rate, batch size, and top-k"},
        {"experiment": "Cross-Validation / Multi-Seed", "purpose": "Report mean +/- std across >= 3 seeds or grouped folds"},
        {"experiment": "Error Analysis", "purpose": "Inspect failure cases and unsupported predictions manually"},
    ]

    repro_items = [
        ("Dataset availability", ("dataset", "available at", "github.com", "huggingface.co", "pubmed", "mimic")),
        ("Model architecture", ("architecture", "layer", "encoder", "transformer", "hidden")),
        ("Hyperparameters", ("learning rate", "batch size", "epoch", "optimizer", "adam", "temperature")),
        ("Random seeds", ("seed", "random_state", "reproduc")),
        ("Evaluation protocol", ("split", "cross-validation", "test set", "metric", "benchmark")),
        ("Code availability", ("github.com", "gitlab.com", "code is available", "open-source")),
        ("Environment / hardware", ("gpu", "a100", "v100", "cpu", "pytorch", "tensorflow", "python")),
    ]

    reproducibility_audit = []
    oa_works = [w for w in works if w.has_full_text and w.full_text]
    for w in oa_works[:6]:
        txt = (w.full_text or "").lower()
        checks = []
        found_cnt = 0
        for label, kws in repro_items:
            matched = any(k in txt for k in kws)
            if matched:
                found_cnt += 1
            checks.append({"item": label, "status": "found" if matched else "not found in text"})
        reproducibility_audit.append(
            {
                "source_title": w.title,
                "source_type": "oa_full_text",
                "score": round(found_cnt / len(repro_items), 2),
                "checks": checks,
            }
        )

    passages_by_pdf: Dict[str, str] = {}
    for p in passages:
        if p.pdf_id:
            passages_by_pdf[p.pdf_id] = passages_by_pdf.get(p.pdf_id, "") + "\n" + p.passage_text
    for pdf in pdfs[:6]:
        txt = passages_by_pdf.get(pdf.id, "").lower()
        checks = []
        found_cnt = 0
        for label, kws in repro_items:
            matched = any(k in txt for k in kws)
            if matched:
                found_cnt += 1
            checks.append({"item": label, "status": "found" if matched else "not found in text"})
        reproducibility_audit.append(
            {
                "source_title": pdf.filename,
                "source_type": "uploaded_pdf",
                "score": round(found_cnt / len(repro_items), 2),
                "checks": checks,
            }
        )

    return {
        "generator": {
            "recommended_baselines": top_algs or ["No baseline algorithms extracted yet — run validation first."],
            "recommended_metrics": top_metrics or ["F1", "AUROC", "Recall@10"],
            "validation_setup": (
                "Use grouped or temporal splits when data has entity/time structure; "
                "report confidence intervals across >= 3 seeds."
            ),
        },
        "critic_flags": critic_flags,
        "experiment_plan": experiment_plan,
        "reproducibility_audit": reproducibility_audit,
    }


def build_phase2_bundle(notebook_id: str, db: Session) -> Dict[str, Any]:
    spec = db.query(DBIdeaSpec).filter(DBIdeaSpec.notebook_id == notebook_id).first()
    works = (
        db.query(DBCandidateWork)
        .filter(DBCandidateWork.notebook_id == notebook_id)
        .order_by(DBCandidateWork.is_top_10.desc(), DBCandidateWork.rerank_score.desc())
        .limit(20)
        .all()
    )
    gaps = db.query(DBResearchGap).filter(DBResearchGap.notebook_id == notebook_id).all()
    comparisons = db.query(DBWorkComparison).filter(DBWorkComparison.notebook_id == notebook_id).all()
    pdfs = db.query(DBNotebookPDF).filter(DBNotebookPDF.notebook_id == notebook_id).all()
    passages = db.query(DBWorkPassage).filter(DBWorkPassage.notebook_id == notebook_id).all()

    return {
        "notebook_id": notebook_id,
        "classified_gaps": classify_and_score_gaps(notebook_id, gaps, works),
        "novelty_assessment": build_novelty_assessment(spec, works),
        "methodology_assistant": build_methodology_assistant(spec, works, comparisons, pdfs, passages),
    }
