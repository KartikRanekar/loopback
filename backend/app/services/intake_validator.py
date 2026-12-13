from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from typing import Any

from pydantic import ValidationError

from app.schemas.intake import IntakeExtractionResult

_PLACEHOLDER_SUMMARIES = {
    "n/a",
    "na",
    "none",
    "unknown",
    "not applicable",
    "no summary",
}

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Matches explicit calendar dates with an unambiguous 4-digit year in evidence quotes:
# - YYYY-MM-DD or YYYY/MM/DD
# - MM/DD/YYYY or DD/MM/YYYY or MM-DD-YYYY
# - Month DD, YYYY or DD Month YYYY (full or 3-letter month name)
_EXPLICIT_DATE_IN_EVIDENCE_RE = re.compile(
    r"(?:"
    r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b|"
    r"\b\d{1,2}[-/]\d{1,2}[-/]\d{4}\b|"
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?(?:,)?\s+\d{4}\b|"
    r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|"
    r"apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
    r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:,)?\s+\d{4}\b"
    r")",
    re.IGNORECASE,
)


class IntakeValidationError(Exception):
    """Raised when structural, evidence, or consistency validation fails."""

    def __init__(self, *, code: str, message: str, reasons: list[str]) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.reasons = reasons


def normalize_evidence_text(value: str) -> str:
    """Normalize text consistently for substring evidence verification."""
    text = unicodedata.normalize("NFKC", value)
    text = (
        text.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", "-")
    )
    text = re.sub(r"\s+", " ", text).strip()
    return text.casefold()


def _has_unambiguous_explicit_date(evidence_quote: str) -> bool:
    return bool(_EXPLICIT_DATE_IN_EVIDENCE_RE.search(normalize_evidence_text(evidence_quote)))


def validate_intake_extraction(
    raw_payload: Any,
    original_query: str,
) -> IntakeExtractionResult:
    """Run Layer A (structural), Layer B (evidence), and Layer C (consistency) checks."""
    # Layer A: Structural validation
    try:
        extraction = IntakeExtractionResult.model_validate(raw_payload)
    except ValidationError as exc:
        reasons = [
            f"{'.'.join(str(part) for part in err.get('loc', ()))}: {err.get('msg')}"
            for err in exc.errors()
        ]
        raise IntakeValidationError(
            code="llm_extraction_failed",
            message="Structured extraction output did not match the required schema.",
            reasons=reasons,
        ) from exc

    normalized_query = normalize_evidence_text(original_query)
    evidence_failures: list[str] = []

    # Layer B: Evidence validation
    for idx, item in enumerate(extraction.support_requirements):
        quote_norm = normalize_evidence_text(item.evidence_quote)
        if not quote_norm or quote_norm not in normalized_query:
            evidence_failures.append(
                f"support_requirements[{idx}].evidence_quote is not an exact quote "
                "from the original query."
            )

    for idx, item in enumerate(extraction.confirmed_facts):
        quote_norm = normalize_evidence_text(item.evidence_quote)
        if not quote_norm or quote_norm not in normalized_query:
            evidence_failures.append(
                f"confirmed_facts[{idx}].evidence_quote is not an exact quote "
                "from the original query."
            )

    for idx, item in enumerate(extraction.relevant_deadlines):
        quote_norm = normalize_evidence_text(item.evidence_quote)
        wording_norm = normalize_evidence_text(item.original_deadline_wording)
        if not quote_norm or quote_norm not in normalized_query:
            evidence_failures.append(
                f"relevant_deadlines[{idx}].evidence_quote is not an exact quote "
                "from the original query."
            )
        elif wording_norm not in quote_norm and wording_norm not in normalized_query:
            evidence_failures.append(
                f"relevant_deadlines[{idx}].original_deadline_wording is not grounded "
                "in the original query."
            )

        if item.normalized_date is not None:
            date_str = item.normalized_date.strip()
            if not _ISO_DATE_RE.match(date_str):
                evidence_failures.append(
                    f"relevant_deadlines[{idx}].normalized_date must be YYYY-MM-DD or null."
                )
            else:
                try:
                    datetime.strptime(date_str, "%Y-%m-%d")
                except ValueError:
                    evidence_failures.append(
                        f"relevant_deadlines[{idx}].normalized_date is not a valid calendar date."
                    )
                if not _has_unambiguous_explicit_date(item.evidence_quote):
                    evidence_failures.append(
                        f"relevant_deadlines[{idx}].normalized_date must be null when "
                        "the evidence quote does not state an explicit calendar date with year."
                    )

    if evidence_failures:
        raise IntakeValidationError(
            code="evidence_validation_failed",
            message="Extracted claims or deadlines failed evidence grounding validation.",
            reasons=evidence_failures,
        )

    # Layer C: Completeness and consistency
    consistency_failures: list[str] = []
    if extraction.is_support_related:
        summary_trimmed = extraction.problem_summary.strip()
        if not summary_trimmed or summary_trimmed.casefold() in _PLACEHOLDER_SUMMARIES:
            consistency_failures.append(
                "problem_summary must be a meaningful non-empty summary for support-related input."
            )
        elif len(summary_trimmed) < 8:
            consistency_failures.append(
                "problem_summary is too short to represent a meaningful summary."
            )

    if consistency_failures:
        raise IntakeValidationError(
            code="llm_extraction_failed",
            message="Extracted case failed completeness and consistency checks.",
            reasons=consistency_failures,
        )

    return extraction
