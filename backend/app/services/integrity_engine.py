import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class IntegrityVerdict:
    verdict: str
    score: float
    verbatim_match: bool
    numeric_consistent: bool
    metadata_match: bool
    matched_quote: str
    reasons: List[str] = field(default_factory=list)


_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "by",
    "from", "as", "is", "are", "was", "were", "that", "this", "it", "be", "we",
    "our", "their", "using", "based", "via", "than", "into", "under", "over",
}


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _extract_numbers(text: str) -> List[str]:
    return re.findall(r"\b\d+(?:\.\d+)?%?\b", text or "")


def _content_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]{3,}", (text or "").lower())
    return {t for t in tokens if t not in _STOPWORDS}


class IntegrityEngine:
    """Unified 4-check verifier for claims against retrieved source passages."""

    @staticmethod
    def check_verbatim(claim: str, passage_text: str, quoted_span: Optional[str] = None) -> tuple[bool, str]:
        norm_passage = _normalize_ws(passage_text)
        if not norm_passage:
            return False, ""

        if quoted_span:
            norm_quote = _normalize_ws(quoted_span)
            if len(norm_quote) >= 12 and norm_quote in norm_passage:
                return True, quoted_span.strip()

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

        return best_overlap >= 0.6, best_sent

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
                matched_quote="",
                reasons=["Empty source passage."],
            )

        verbatim_ok, best_quote = cls.check_verbatim(claim, passage_text, quoted_span=quoted_span)
        numeric_ok, num_reasons = cls.check_numeric_consistency(claim, passage_text)
        meta_ok, meta_reasons = cls.check_metadata(claimed_metadata, source_metadata)

        claim_tokens = _content_tokens(claim)
        passage_tokens = _content_tokens(passage_text)
        lexical_score = (
            len(claim_tokens & passage_tokens) / max(1, len(claim_tokens))
            if claim_tokens
            else 0.0
        )

        reasons = [*num_reasons, *meta_reasons]
        if not meta_ok:
            verdict = "CONTRADICTED"
        elif verbatim_ok and numeric_ok:
            verdict = "SUPPORTED"
        elif lexical_score >= 0.45 and numeric_ok:
            verdict = "PARTIAL"
            reasons.append("Partial lexical support; exact quote match not found.")
        elif not numeric_ok and lexical_score >= 0.4:
            verdict = "PARTIAL"
        else:
            verdict = "UNSUPPORTED"
            reasons.append("Insufficient overlap between claim and source passage.")

        score = round(
            min(
                1.0,
                (0.45 if verbatim_ok else 0.0)
                + (0.25 if numeric_ok else 0.0)
                + (0.15 if meta_ok else 0.0)
                + 0.15 * lexical_score,
            ),
            3,
        )

        return IntegrityVerdict(
            verdict=verdict,
            score=score,
            verbatim_match=verbatim_ok,
            numeric_consistent=numeric_ok,
            metadata_match=meta_ok,
            matched_quote=best_quote,
            reasons=reasons,
        )
