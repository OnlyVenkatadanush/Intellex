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
    DBWorkComparison,
    DBWorkPassage,
)
from backend.app.services.integrity_engine import IntegrityEngine

_GAP_CATEGORY_RULES = [
    ("Dataset", ("dataset", "cohort", "corpus", "annotation", "sample size", "underrepresented")),
    ("Scalability", ("scale", "scalability", "latency", "memory", "throughput", "runtime")),
    ("Evaluation", ("metric", "ablation", "baseline", "validation", "evaluation protocol")),
    ("Domain", ("cross-domain", "clinical", "biomedical", "generaliz", "domain transfer")),
    ("Temporal", ("outdated", "temporal", "drift", "recent", "post-2023", "newer")),
    ("Performance", ("accuracy", "recall", "precision", "f1", "error rate", "hallucinat")),
    ("Methodological", ("method", "architect", "algorithm", "training", "optimization")),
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

_REPRO_REGEXES = [
    ("Dataset availability", re.compile(r"(?:dataset|corpus|benchmark)\s+(?:is\s+)?(?:available|hosted|released|from)\s+[^\n.]{3,80}", re.IGNORECASE)),
    ("Model architecture", re.compile(r"(?:\d+-layer|transformer|encoder|decoder|hidden\s+size|architecture)[^\n.]{0,80}", re.IGNORECASE)),
    ("Hyperparameters", re.compile(r"(?:learning\s+rate|batch\s+size|epochs?|lr)\s*(?:=|is|of|:)?\s*\d+(?:\.\d+)?(?:e-?\d+)?", re.IGNORECASE)),
    ("Random seeds", re.compile(r"(?:random\s+)?seeds?\s*(?:=|is|of|:)?\s*\d+", re.IGNORECASE)),
    ("Evaluation protocol", re.compile(r"(?:train/test|cross-validation|\d+-fold|validation\s+split|test\s+set)[^\n.]{0,60}", re.IGNORECASE)),
    ("Code availability", re.compile(r"https?://(?:github|gitlab)\.com/[A-Za-z0-9_.\-/]+|(?:github|gitlab)\.com/[A-Za-z0-9_.\-/]+", re.IGNORECASE)),
    ("Environment / hardware", re.compile(r"(?:a100|v100|t4|rtx\s*\d{4}|tpu|pytorch\s*\d[\d.]*|tensorflow\s*\d[\d.]*)", re.IGNORECASE)),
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
        cat_scores = {
            label: sum(1 for k in kws if k in blob)
            for label, kws in _GAP_CATEGORY_RULES
        }
        best_cat = max(cat_scores.items(), key=lambda x: x[1])
        gap_type = best_cat[0] if best_cat[1] > 0 else "Methodological"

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

        gap_tokens = {t for t in re.findall(r"[a-z0-9]{4,}", f"{g.title} {g.description}".lower())}
        contradict_count = 0
        for w in works:
            if w.id in supp_ids:
                continue
            abs_text = w.abstract_text or ""
            w_tokens = {t for t in re.findall(r"[a-z0-9]{4,}", abs_text.lower())}
            if len(gap_tokens & w_tokens) >= 3:
                pol_ok, _ = IntegrityEngine.check_polarity_and_relation(g.description, abs_text)
                if not pol_ok:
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
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", f"{w.title}. {w.abstract_text or ''}") if s.strip()]
            for sent in sentences:
                s_tokens = {t for t in re.findall(r"[a-z0-9]{4,}", sent.lower())}
                if not tokens or not s_tokens:
                    continue
                overlap = len(tokens & s_tokens) / max(1, len(tokens))
                if overlap > best_score:
                    best_score = overlap
                    best_work = w
                    best_quote = sent[:260]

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


def _audit_repro_text(text: str) -> tuple[float, List[Dict[str, str]]]:
    checks = []
    found_cnt = 0
    for label, pattern in _REPRO_REGEXES:
        m = pattern.search(text or "")
        if m:
            found_cnt += 1
            checks.append({"item": label, "status": "found", "quote": m.group(0).strip()[:160]})
        else:
            checks.append({"item": label, "status": "not found in text", "quote": ""})
    return round(found_cnt / len(_REPRO_REGEXES), 2), checks


def build_methodology_assistant(
    spec: DBIdeaSpec | None,
    works: List[DBCandidateWork],
    comparisons: List[DBWorkComparison],
    pdfs: List[DBNotebookPDF],
    passages: List[DBWorkPassage],
) -> Dict[str, Any]:
    alg_counts: Counter[str] = Counter()
    metric_counts: Counter[str] = Counter()
    alg_re = re.compile(r"\b(?:cross-encoder|bi-encoder|colbert|transformer|bert|roberta|deberta|xgboost|lightgbm|gnn|bm25|bge-small|minilm)\b", re.IGNORECASE)
    met_re = re.compile(r"\b(?:recall@\d+|ndcg(?:@\d+)?|auroc|auprc|f1|accuracy|precision|recall|mrr)\b", re.IGNORECASE)

    for w in works[:15]:
        blob = f"{w.title} {w.abstract_text or ''}"
        for a in {m.group(0).lower() for m in alg_re.finditer(blob)}:
            alg_counts[a] += 1
        for m in {m.group(0).upper() for m in met_re.finditer(blob)}:
            metric_counts[m] += 1

    total_w = max(1, len(works[:15]))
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

    reproducibility_audit = []
    for w in [w for w in works if w.has_full_text and w.full_text][:6]:
        score, checks = _audit_repro_text(w.full_text or "")
        reproducibility_audit.append({"source_title": w.title, "source_type": "oa_full_text", "score": score, "checks": checks})

    passages_by_pdf: Dict[str, str] = {}
    for p in passages:
        if p.pdf_id:
            passages_by_pdf[p.pdf_id] = passages_by_pdf.get(p.pdf_id, "") + "\n" + p.passage_text
    for pdf in pdfs[:6]:
        score, checks = _audit_repro_text(passages_by_pdf.get(pdf.id, ""))
        reproducibility_audit.append({"source_title": pdf.filename, "source_type": "uploaded_pdf", "score": score, "checks": checks})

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
