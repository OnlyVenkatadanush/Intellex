import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.infrastructure.db.models import DBClaim, DBEvidence


@dataclass
class IntegrityVerdict:
    verdict: str
    score: float
    verbatim_match: bool
    numeric_consistent: bool
    metadata_match: bool
    polarity_consistent: bool
    matched_quote: str
    reasons: List[str] = field(default_factory=list)


_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "by",
    "from", "as", "is", "are", "was", "were", "that", "this", "it", "be", "we",
    "our", "their", "using", "based", "via", "than", "into", "under", "over",
}

_NEG_TOKENS = {
    "not", "no", "never", "without", "neither", "cannot", "cant", "can't",
    "fails", "failed", "fail", "underperform", "underperforms", "underperformed",
    "worse", "lower", "decreases", "degrades", "inferior",
}

_POS_COMP_RE = re.compile(
    r"\b([a-z0-9][a-z0-9\-]{1,30})(?:\s+(?:models?|methods?|baselines?|systems?))?\s+(?:outperforms?|beats?|exceeds?|is\s+(?:better|higher|superior)\s+than)\s+([a-z0-9][a-z0-9\-]{1,30})\b",
    re.IGNORECASE,
)


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _extract_numbers(text: str) -> List[str]:
    return re.findall(r"\b\d+(?:\.\d+)?%?\b", text or "")


def _content_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]{3,}", (text or "").lower())
    return {t for t in tokens if t not in _STOPWORDS}


class IntegrityEngine:
    """Unified verifier for claims against retrieved source passages."""

    @staticmethod
    def check_verbatim(claim: str, passage_text: str, quoted_span: Optional[str] = None) -> tuple[bool, str]:
        norm_passage = _normalize_ws(passage_text)
        if not norm_passage:
            return False, ""

        if quoted_span:
            norm_quote = _normalize_ws(quoted_span)
            if len(norm_quote) >= 10 and norm_quote in norm_passage:
                return True, quoted_span.strip()
            return False, ""

        norm_claim = _normalize_ws(claim)
        if len(norm_claim) >= 12 and norm_claim in norm_passage:
            return True, claim.strip()

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", passage_text or "") if s.strip()]
        claim_tokens = _content_tokens(claim)
        best_sent = ""
        best_overlap = 0.0
        for sent in sentences:
            sent_tokens = _content_tokens(sent)
            if not claim_tokens or not sent_tokens:
                continue
            overlap = len(claim_tokens & sent_tokens) / max(1, len(claim_tokens))
            if overlap > best_overlap:
                best_overlap = overlap
                best_sent = sent

        return False, best_sent

    @staticmethod
    def check_numeric_consistency(claim: str, passage_text: str) -> tuple[bool, List[str]]:
        claim_nums = _extract_numbers(claim)
        if not claim_nums:
            return True, []
        passage_nums = set(_extract_numbers(passage_text))
        missing = [n for n in claim_nums if n not in passage_nums]
        if missing:
            return False, [f"Numeric value(s) {', '.join(missing)} not found in cited passage."]
        return True, []

    @staticmethod
    def check_polarity_and_relation(claim: str, passage_text: str) -> tuple[bool, List[str]]:
        claim_low = (claim or "").lower()
        passage_low = (passage_text or "").lower()
        claim_tokens = set(re.findall(r"[a-z']+", claim_low))
        passage_tokens = set(re.findall(r"[a-z']+", passage_low))

        c_neg = bool(claim_tokens & _NEG_TOKENS)
        p_neg = bool(passage_tokens & _NEG_TOKENS)
        if c_neg != p_neg and len(_content_tokens(claim) & _content_tokens(passage_text)) >= 2:
            return False, ["Negation or directional polarity differs between claim and passage."]

        c_comp = _POS_COMP_RE.search(claim_low)
        p_comp = _POS_COMP_RE.search(passage_low)
        if c_comp and p_comp:
            c_a, c_b = c_comp.group(1), c_comp.group(2)
            p_a, p_b = p_comp.group(1), p_comp.group(2)
            if c_a == p_b and c_b == p_a:
                return False, [f"Comparative direction reversed: '{c_a} > {c_b}' vs '{p_a} > {p_b}'."]

        return True, []

    @staticmethod
    def check_metadata(
        claimed_metadata: Optional[Dict[str, Any]],
        source_metadata: Optional[Dict[str, Any]],
    ) -> tuple[bool, List[str]]:
        if not claimed_metadata or not source_metadata:
            return True, []
        reasons: List[str] = []

        c_doi = (claimed_metadata.get("doi") or "").strip().lower()
        s_doi = (source_metadata.get("doi") or "").strip().lower()
        if c_doi and s_doi and c_doi != s_doi:
            reasons.append(f"DOI mismatch: claimed {c_doi}, source {s_doi}.")

        c_year = str(claimed_metadata.get("year") or "").strip()
        s_year = str(source_metadata.get("year") or "").strip()
        if c_year and s_year and c_year != s_year:
            reasons.append(f"Year mismatch: claimed {c_year}, source {s_year}.")

        return len(reasons) == 0, reasons

    @classmethod
    def verify_claim_against_passage(
        cls,
        claim: str,
        passage_text: str,
        quoted_span: Optional[str] = None,
        claimed_metadata: Optional[Dict[str, Any]] = None,
        source_metadata: Optional[Dict[str, Any]] = None,
    ) -> IntegrityVerdict:
        if not (passage_text or "").strip():
            return IntegrityVerdict(
                verdict="UNSUPPORTED",
                score=0.0,
                verbatim_match=False,
                numeric_consistent=False,
                metadata_match=False,
                polarity_consistent=False,
                matched_quote="",
                reasons=["Empty source passage."],
            )

        verbatim_ok, best_quote = cls.check_verbatim(claim, passage_text, quoted_span=quoted_span)
        numeric_ok, num_reasons = cls.check_numeric_consistency(claim, passage_text)
        polarity_ok, pol_reasons = cls.check_polarity_and_relation(claim, passage_text)
        meta_ok, meta_reasons = cls.check_metadata(claimed_metadata, source_metadata)

        claim_tokens = _content_tokens(claim)
        passage_tokens = _content_tokens(passage_text)
        lexical_score = (
            len(claim_tokens & passage_tokens) / max(1, len(claim_tokens))
            if claim_tokens
            else 0.0
        )

        reasons = [*num_reasons, *pol_reasons, *meta_reasons]
        if not meta_ok:
            verdict = "METADATA_MISMATCH"
        elif not polarity_ok:
            verdict = "CONTRADICTED"
        elif not numeric_ok:
            verdict = "CONTRADICTED" if lexical_score >= 0.4 else "UNSUPPORTED"
        elif verbatim_ok:
            verdict = "SUPPORTED"
        elif lexical_score >= 0.5:
            verdict = "PARTIAL"
            reasons.append("Lexical overlap found without exact verbatim quote match.")
        else:
            verdict = "UNSUPPORTED"
            reasons.append("Insufficient overlap between claim and source passage.")

        score = round(
            min(
                1.0,
                (0.45 if verbatim_ok else 0.0)
                + (0.25 if numeric_ok else 0.0)
                + (0.15 if polarity_ok else 0.0)
                + (0.15 * lexical_score if meta_ok else 0.0),
            ),
            3,
        )

        return IntegrityVerdict(
            verdict=verdict,
            score=score,
            verbatim_match=verbatim_ok,
            numeric_consistent=numeric_ok,
            metadata_match=meta_ok,
            polarity_consistent=polarity_ok,
            matched_quote=best_quote,
            reasons=reasons,
        )

    @staticmethod
    def persist_claim_evidence(
        db: Session,
        notebook_id: str,
        claim_text: str,
        claim_type: str,
        verdict: IntegrityVerdict,
        passage_id: Optional[str] = None,
        work_id: Optional[str] = None,
    ) -> DBClaim:
        claim_row = DBClaim(
            id=str(uuid.uuid4()),
            notebook_id=notebook_id,
            claim_text=claim_text[:2000],
            claim_type=claim_type,
            confidence=verdict.score,
            status=verdict.verdict,
        )
        db.add(claim_row)
        db.flush()
        ev_row = DBEvidence(
            id=str(uuid.uuid4()),
            claim_id=claim_row.id,
            passage_id=passage_id,
            work_id=work_id,
            verbatim_match=verdict.verbatim_match,
            numeric_consistent=verdict.numeric_consistent,
            entailment_score=verdict.score,
            metadata_match=verdict.metadata_match,
            verdict=verdict.verdict,
            matched_quote=(verdict.matched_quote or "")[:1000],
        )
        db.add(ev_row)
        return claim_row
