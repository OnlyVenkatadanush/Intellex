import re
import uuid
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.app.infrastructure.db.models import (
    DBCandidateWork,
    DBClaim,
    DBEvidence,
    DBNotebookPDF,
    DBResearchGap,
    DBResearchMemory,
    DBWorkPassage,
)
from backend.app.infrastructure.llm.manager import LLMManager
from backend.app.services.integrity_engine import IntegrityEngine

_DATASET_TOKEN_RE = re.compile(
    r"\b(?:mimic-iv|mimic-iii|pubmedqa|scifact|ms\s*marco|beir|hotpotqa|fever|squad|imagenet|cifar-?10|cifar-?100|glue|mmlu)\b",
    re.IGNORECASE,
)
_METRIC_TOKEN_RE = re.compile(
    r"\b(?:accuracy|f1|recall(?:@\d+)?|precision|auroc|auprc|latency|ndcg)\b",
    re.IGNORECASE,
)
_DOI_RE = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Za-z0-9]+\b")


def format_citation(work: DBCandidateWork, style: str) -> str:
    authors = work.authors or ["Unknown Author"]
    year = work.year or "n.d."
    title = work.title or "Untitled"
    venue = work.venue or "Preprint"
    doi = f"https://doi.org/{work.doi}" if work.doi else (work.url or "")

    style_low = style.lower().strip()
    if style_low == "bibtex":
        first_last = re.sub(r"[^a-zA-Z0-9]", "", authors[0].split()[-1].lower()) or "ref"
        key = f"{first_last}{year}"
        author_str = " and ".join(authors)
        return (
            f"@article{{{key},\n"
            f"  title = {{{title}}},\n"
            f"  author = {{{author_str}}},\n"
            f"  journal = {{{venue}}},\n"
            f"  year = {{{year}}}"
            + (f",\n  doi = {{{work.doi}}}" if work.doi else "")
            + "\n}"
        )
    if style_low == "ieee":
        author_str = ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else "")
        return f'{author_str}, "{title}," {venue}, {year}. {doi}'.strip()
    if style_low == "mla":
        author_str = authors[0] + (", et al." if len(authors) > 1 else "")
        return f'{author_str}. "{title}." {venue}, {year}. {doi}'.strip()
    if style_low == "chicago":
        author_str = ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else "")
        return f'{author_str}. "{title}." {venue} ({year}). {doi}'.strip()
    author_str = ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else "")
    return f"{author_str} ({year}). {title}. {venue}. {doi}".strip()


def detect_cross_paper_contradictions(works: List[DBCandidateWork]) -> List[Dict[str, Any]]:
    pos_terms = ("outperform", "superior", "improves", "higher", "better than")
    neg_terms = ("underperform", "fails", "worse", "degrades", "lower", "no improvement")

    claim_rows: List[Dict[str, Any]] = []
    for w in works[:15]:
        text = f"{w.abstract_text or ''}\n{(w.full_text or '')[:3000]}"
        for sent in re.split(r"(?<=[.!?])\s+", text):
            low = sent.lower()
            m_met = _METRIC_TOKEN_RE.search(low)
            m_ds = _DATASET_TOKEN_RE.search(low)
            if not m_met or not m_ds:
                continue
            metric = m_met.group(0).lower()
            dataset = re.sub(r"\s+", "", m_ds.group(0).lower())
            if any(p in low for p in pos_terms):
                claim_rows.append({"work": w, "metric": metric, "dataset": dataset, "direction": "positive", "sentence": sent.strip()[:280]})
            elif any(n in low for n in neg_terms):
                claim_rows.append({"work": w, "metric": metric, "dataset": dataset, "direction": "negative", "sentence": sent.strip()[:280]})

    conflicts: List[Dict[str, Any]] = []
    seen_pairs = set()
    for a in claim_rows:
        for b in claim_rows:
            if a["work"].id == b["work"].id:
                continue
            if a["metric"] == b["metric"] and a["dataset"] == b["dataset"] and a["direction"] != b["direction"]:
                pair_key = tuple(sorted([a["work"].id, b["work"].id]) + [a["metric"], a["dataset"]])
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)
                pol_ok, _ = IntegrityEngine.check_polarity_and_relation(a["sentence"], b["sentence"])
                if not pol_ok:
                    conflicts.append(
                        {
                            "label": "candidate_conflict",
                            "metric": a["metric"],
                            "dataset": a["dataset"],
                            "paper_a": {"title": a["work"].title, "year": a["work"].year or "", "claim": a["sentence"]},
                            "paper_b": {"title": b["work"].title, "year": b["work"].year or "", "claim": b["sentence"]},
                            "possible_reasons": (
                                f"Both report on '{a['dataset']}' ({a['metric']}) with opposite polarity; "
                                "differences in model family, split, or tuning may explain the conflict."
                            ),
                        }
                    )
    return conflicts[:8]


def extract_smart_annotations(works: List[DBCandidateWork], pdfs: List[DBNotebookPDF], passages: List[DBWorkPassage]) -> List[Dict[str, Any]]:
    annotations: List[Dict[str, Any]] = []
    categories = [
        ("Definition", ("defined as", "we define", "refers to")),
        ("Methodology", ("we propose", "our method", "architecture", "pipeline")),
        ("Results", ("achieve", "outperform", "recall", "accuracy", "f1")),
        ("Limitations", ("limitation", "however", "drawback", "shortcoming")),
        ("Future Work", ("future work", "in future", "we plan to")),
    ]

    for w in works[:8]:
        txt = f"{w.abstract_text or ''}\n{(w.full_text or '')[:3000]}"
        items = []
        for sent in re.split(r"(?<=[.!?])\s+", txt):
            low = sent.lower()
            for cat, kws in categories:
                if any(k in low for k in kws):
                    items.append({"category": cat, "text": sent.strip()[:280]})
                    break
        if items:
            annotations.append({"source_title": w.title, "source_type": "paper", "items": items[:6]})

    pdf_text_map: Dict[str, str] = {}
    for p in passages:
        if p.pdf_id:
            pdf_text_map[p.pdf_id] = pdf_text_map.get(p.pdf_id, "") + "\n" + p.passage_text
    for pdf in pdfs[:4]:
        txt = pdf_text_map.get(pdf.id, "")[:4000]
        items = []
        for sent in re.split(r"(?<=[.!?])\s+", txt):
            low = sent.lower()
            for cat, kws in categories:
                if any(k in low for k in kws):
                    items.append({"category": cat, "text": sent.strip()[:280]})
                    break
        if items:
            annotations.append({"source_title": pdf.filename, "source_type": "pdf", "items": items[:6]})
    return annotations


async def generate_literature_review(notebook_id: str, db: Session) -> Dict[str, Any]:
    works = (
        db.query(DBCandidateWork)
        .filter(DBCandidateWork.notebook_id == notebook_id)
        .order_by(DBCandidateWork.is_top_10.desc(), DBCandidateWork.rerank_score.desc())
        .limit(10)
        .all()
    )
    gaps = db.query(DBResearchGap).filter(DBResearchGap.notebook_id == notebook_id).all()

    if not works:
        return {"markdown": "", "verified_sentences": [], "citation_count": 0}

    sources_block = "\n".join(
        f"[{i+1}] {w.title} ({w.year or 'n.d.'}): {(w.abstract_text or '')[:350]}"
        for i, w in enumerate(works)
    )
    gaps_block = "\n".join(f"- {g.title}: {g.description}" for g in gaps[:5])

    prompt = (
        "Write a concise, evidence-grounded Literature Review with 6 sections: "
        "Introduction, Historical Background, Existing Approaches, Comparative Analysis, Limitations, Identified Gaps. "
        "Cite sources inline using [1], [2], etc. ONLY make claims supported by the sources below.\n\n"
        f"Sources:\n{sources_block}\n\nGaps:\n{gaps_block}"
    )
    try:
        provider = LLMManager.get_provider()
        review_text = await provider.generate_text(
            prompt,
            "You are an academic literature review synthesizer. Never invent citations.",
            temperature=0.2,
        )
    except Exception:
        review_text = (
            "## Introduction\n"
            f"This review synthesizes {len(works)} retrieved works [1].\n\n"
            "## Existing Approaches\n"
            + "\n".join(f"- [{i+1}] {w.title} ({w.year or 'n.d.'}): {(w.abstract_text or '')[:180]}" for i, w in enumerate(works[:5]))
            + "\n\n## Identified Gaps\n"
            + ("\n".join(f"- {g.title}: {g.description}" for g in gaps[:3]) or "- Further comparative benchmarking is needed.")
        )

    db.query(DBClaim).filter(DBClaim.notebook_id == notebook_id, DBClaim.claim_type == "lit_review").delete()
    verified_sentences = []
    for sent in re.split(r"(?<=[.!?])\s+", review_text):
        m = re.search(r"\[(\d+)\]", sent)
        if not m:
            continue
        idx = int(m.group(1)) - 1
        if 0 <= idx < len(works):
            w = works[idx]
            iv = IntegrityEngine.verify_claim_against_passage(sent, w.abstract_text or w.full_text or "")
            IntegrityEngine.persist_claim_evidence(
                db=db,
                notebook_id=notebook_id,
                claim_text=sent.strip(),
                claim_type="lit_review",
                verdict=iv,
                work_id=w.id,
            )
            verified_sentences.append(
                {
                    "sentence": sent.strip()[:260],
                    "citation_index": idx + 1,
                    "paper_title": w.title,
                    "verdict": iv.verdict,
                    "score": iv.score,
                }
            )
    db.commit()

    return {
        "markdown": review_text,
        "verified_sentences": verified_sentences[:20],
        "citation_count": len(works),
    }


def verify_draft_text(notebook_id: str, draft_text: str, db: Session) -> Dict[str, Any]:
    works = (
        db.query(DBCandidateWork)
        .filter(DBCandidateWork.notebook_id == notebook_id)
        .order_by(DBCandidateWork.is_top_10.desc(), DBCandidateWork.rerank_score.desc())
        .all()
    )
    passages = db.query(DBWorkPassage).filter(DBWorkPassage.notebook_id == notebook_id).all()
    known_dois = {w.doi.lower().strip(): w for w in works if w.doi}

    db.query(DBClaim).filter(DBClaim.notebook_id == notebook_id, DBClaim.claim_type == "draft_check").delete()

    results = []
    for sent in re.split(r"(?<=[.!?])\s+", (draft_text or "").strip()):
        sent = sent.strip()
        if len(sent) < 12:
            continue

        doi_match = _DOI_RE.search(sent)
        cite_idx_match = re.search(r"\[(\d+)\]", sent)
        citation_exists = True
        target_works = works
        if doi_match:
            doi_val = doi_match.group(0).lower().strip()
            if doi_val not in known_dois:
                citation_exists = False
            else:
                target_works = [known_dois[doi_val]]
        elif cite_idx_match:
            idx = int(cite_idx_match.group(1)) - 1
            if not (0 <= idx < len(works)):
                citation_exists = False
            else:
                target_works = [works[idx]]

        if not citation_exists:
            iv = IntegrityEngine.verify_claim_against_passage(sent, "")
            iv.verdict = "UNVERIFIABLE_CITATION"
            iv.reasons = ["Referenced DOI or citation index not found in notebook sources."]
            IntegrityEngine.persist_claim_evidence(db, notebook_id, sent, "draft_check", iv)
            results.append(
                {
                    "sentence": sent,
                    "verdict": iv.verdict,
                    "score": 0.0,
                    "matched_source": "Not found in notebook sources",
                    "matched_quote": "",
                    "reasons": iv.reasons,
                }
            )
            continue

        work_title_map = {w.id: w.title for w in works}
        corpus_texts = [(w.id, None, w.title, w.abstract_text or w.full_text or "") for w in target_works] + [
            (p.work_id, p.id, work_title_map.get(p.work_id, f"Passage ({p.source_scope})"), p.passage_text)
            for p in passages[:40]
        ]
        best_verdict = None
        best_meta = (None, None, "")
        for wid, pid, title, p_txt in corpus_texts:
            iv = IntegrityEngine.verify_claim_against_passage(sent, p_txt)
            if best_verdict is None or iv.score > best_verdict.score:
                best_verdict = iv
                best_meta = (wid, pid, title)

        if best_verdict is not None:
            IntegrityEngine.persist_claim_evidence(
                db=db,
                notebook_id=notebook_id,
                claim_text=sent,
                claim_type="draft_check",
                verdict=best_verdict,
                passage_id=best_meta[1],
                work_id=best_meta[0],
            )
        results.append(
            {
                "sentence": sent,
                "verdict": best_verdict.verdict if best_verdict else "UNSUPPORTED",
                "score": best_verdict.score if best_verdict else 0.0,
                "matched_source": best_meta[2],
                "matched_quote": best_verdict.matched_quote if best_verdict else "",
                "reasons": best_verdict.reasons if best_verdict else ["No matching passage found."],
            }
        )

    db.commit()

    overclaim_words = ("always", "never", "proves", "guaranteed", "100%", "completely solves", "first ever")
    quality_flags = [
        f"Avoid overclaim phrasing '{w}' in academic drafts."
        for w in overclaim_words
        if re.search(rf"\b{re.escape(w)}\b", draft_text.lower())
    ]

    return {"sentence_checks": results, "quality_flags": quality_flags}


def list_claims_with_evidence(notebook_id: str, db: Session) -> List[Dict[str, Any]]:
    claims = (
        db.query(DBClaim)
        .filter(DBClaim.notebook_id == notebook_id)
        .order_by(DBClaim.created_at.desc())
        .limit(100)
        .all()
    )
    out = []
    for c in claims:
        evs = db.query(DBEvidence).filter(DBEvidence.claim_id == c.id).all()
        out.append(
            {
                "id": c.id,
                "claim_text": c.claim_text,
                "claim_type": c.claim_type,
                "confidence": c.confidence,
                "status": c.status,
                "evidence": [
                    {
                        "id": e.id,
                        "work_id": e.work_id,
                        "passage_id": e.passage_id,
                        "verbatim_match": e.verbatim_match,
                        "numeric_consistent": e.numeric_consistent,
                        "metadata_match": e.metadata_match,
                        "verdict": e.verdict,
                        "matched_quote": e.matched_quote,
                    }
                    for e in evs
                ],
            }
        )
    return out


def list_memories(notebook_id: str, user_id: str, db: Session) -> List[Dict[str, Any]]:
    rows = (
        db.query(DBResearchMemory)
        .filter(DBResearchMemory.notebook_id == notebook_id, DBResearchMemory.user_id == user_id)
        .order_by(DBResearchMemory.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "memory_type": r.memory_type,
            "content": r.content,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


def add_memory(notebook_id: str, user_id: str, memory_type: str, content: str, db: Session) -> Dict[str, Any]:
    row = DBResearchMemory(
        id=str(uuid.uuid4()),
        notebook_id=notebook_id,
        user_id=user_id,
        memory_type=memory_type,
        content=content.strip(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "memory_type": row.memory_type,
        "content": row.content,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }
