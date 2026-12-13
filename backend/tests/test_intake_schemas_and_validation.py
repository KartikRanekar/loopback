from __future__ import annotations

import pytest

from app.core.config import (
    Settings,
    normalize_groq_base_url,
    validate_groq_configuration,
)
from app.db.session import build_asyncpg_engine_config
from app.schemas.intake import IntakeRequest
from app.services.intake_validator import (
    IntakeValidationError,
    normalize_evidence_text,
    validate_intake_extraction,
)


def _valid_payload(query: str) -> dict:
    return {
        "is_support_related": True,
        "input_clarity": "clear",
        "problem_summary": (
            "Student requests help coordinating housing extension and tuition payment."
        ),
        "support_requirements": [
            {
                "requirement": "Coordinate tuition payment extension",
                "evidence_quote": "need help extending my tuition payment",
            }
        ],
        "confirmed_facts": [
            {
                "fact": "Student has an upcoming bill deadline",
                "evidence_quote": "due on May 15, 2026",
            }
        ],
        "relevant_deadlines": [
            {
                "original_deadline_wording": "May 15, 2026",
                "normalized_date": "2026-05-15",
                "evidence_quote": "due on May 15, 2026",
            }
        ],
        "missing_information": [
            {
                "information_needed": "Academic term",
                "why_needed": "Needed to route to the right billing cycle",
                "clarification_question": "Which academic term is this tuition bill for?",
                "blocking_for_approval": False,
            }
        ],
    }


def test_intake_request_rejects_empty_and_whitespace_only() -> None:
    with pytest.raises(ValueError):
        IntakeRequest(query="")
    with pytest.raises(ValueError):
        IntakeRequest(query="   \n\t  ")


def test_intake_request_trims_outer_whitespace_only() -> None:
    req = IntakeRequest(query="  I need   help with advising. \n")
    assert req.query == "I need   help with advising."


def test_intake_request_forbids_extra_fields() -> None:
    with pytest.raises(ValueError):
        IntakeRequest(query="Need financial aid guidance.", unexpected="bad")  # type: ignore[call-arg]


def test_validator_accepts_valid_evidence_grounded_extraction() -> None:
    query = (
        "I need help extending my tuition payment because it is due on May 15, 2026."
    )
    result = validate_intake_extraction(_valid_payload(query), query)
    assert result.is_support_related is True
    assert result.relevant_deadlines[0].normalized_date == "2026-05-15"


def test_validator_normalizes_whitespace_and_case_for_evidence_match() -> None:
    query = "I   Need Help\nExtending My Tuition Payment because it is DUE ON May 15, 2026."
    result = validate_intake_extraction(_valid_payload(query), query)
    assert len(result.confirmed_facts) == 1


def test_validator_rejects_extra_properties_and_confidence_score() -> None:
    query = "I need help extending my tuition payment because it is due on May 15, 2026."
    payload = _valid_payload(query)
    payload["confidence_score"] = 0.95
    with pytest.raises(IntakeValidationError) as exc_info:
        validate_intake_extraction(payload, query)
    assert exc_info.value.code == "llm_extraction_failed"


def test_validator_rejects_unsupported_evidence_quote() -> None:
    query = "I need help extending my tuition payment because it is due on May 15, 2026."
    payload = _valid_payload(query)
    payload["confirmed_facts"][0]["evidence_quote"] = "I am a sophomore in biology"
    with pytest.raises(IntakeValidationError) as exc_info:
        validate_intake_extraction(payload, query)
    assert exc_info.value.code == "evidence_validation_failed"


def test_validator_rejects_invented_or_vague_normalized_deadline() -> None:
    query = "I need help extending my tuition payment by next Friday."
    payload = {
        "is_support_related": True,
        "input_clarity": "partially_clear",
        "problem_summary": "Student needs help extending tuition payment before next Friday.",
        "support_requirements": [],
        "confirmed_facts": [],
        "relevant_deadlines": [
            {
                "original_deadline_wording": "next Friday",
                "normalized_date": "2026-12-18",
                "evidence_quote": "by next Friday",
            }
        ],
        "missing_information": [],
    }
    with pytest.raises(IntakeValidationError) as exc_info:
        validate_intake_extraction(payload, query)
    assert exc_info.value.code == "evidence_validation_failed"


def test_validator_allows_empty_lists_and_ambiguous_null_date() -> None:
    query = "I am feeling overwhelmed with classes and might miss my deadline next week."
    payload = {
        "is_support_related": True,
        "input_clarity": "unclear",
        "problem_summary": (
            "Student feels overwhelmed with coursework and mentions an "
            "unspecified deadline next week."
        ),
        "support_requirements": [],
        "confirmed_facts": [],
        "relevant_deadlines": [
            {
                "original_deadline_wording": "next week",
                "normalized_date": None,
                "evidence_quote": "deadline next week",
            }
        ],
        "missing_information": [
            {
                "information_needed": "Specific course or department deadline",
                "why_needed": "Determines which academic unit can grant an extension",
                "clarification_question": "Which class or office has the deadline next week?",
                "blocking_for_approval": True,
            }
        ],
    }
    result = validate_intake_extraction(payload, query)
    assert result.input_clarity == "unclear"
    assert result.relevant_deadlines[0].normalized_date is None


def test_normalize_evidence_text_handles_curly_quotes_and_dashes() -> None:
    assert normalize_evidence_text("Student’s  aid — urgent") == "student's aid - urgent"


def test_asyncpg_engine_config_handles_supabase_ssl_and_pooler() -> None:
    cleaned_url, connect_args = build_asyncpg_engine_config(
        "postgresql://user:pass@aws-0-us-east-1.pooler.supabase.com:6543/postgres?sslmode=require"
    )
    assert cleaned_url.startswith("postgresql+asyncpg://")
    assert "sslmode" not in cleaned_url
    assert connect_args["ssl"] == "require"
    assert connect_args["statement_cache_size"] == 0


def test_validate_groq_configuration_requires_provider_key_model() -> None:
    settings = Settings(llm_provider="openai", llm_api_key="k", llm_model="m")
    with pytest.raises(ValueError, match="groq"):
        validate_groq_configuration(settings)


def test_normalize_groq_base_url_strips_redundant_openai_v1_suffix() -> None:
    assert normalize_groq_base_url(None) is None
    assert normalize_groq_base_url("   ") is None
    assert normalize_groq_base_url("https://api.groq.com") == "https://api.groq.com"
    assert (
        normalize_groq_base_url("https://api.groq.com/openai/v1")
        == "https://api.groq.com"
    )
    assert (
        normalize_groq_base_url("https://api.groq.com/openai/v1/")
        == "https://api.groq.com"
    )
