from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[A-Za-z]{2,}")


def normalize_email(value: str | None) -> str | None:
    """Trim and sanity-check one address. Blank means "not provided"."""
    trimmed = (value or "").strip()
    if not trimmed:
        return None
    if not _EMAIL_RE.fullmatch(trimmed):
        raise ValueError("Enter one valid email address.")
    return trimmed


class StrictBaseModel(BaseModel):
    """Base schema with extra fields forbidden."""

    model_config = ConfigDict(extra="forbid")


class IntakeRequest(StrictBaseModel):
    """Natural-language student support query submitted by a coordinator."""

    query: str
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    student_email: str | None = Field(default=None, max_length=320)

    @field_validator("student_email")
    @classmethod
    def check_student_email(cls, value: str | None) -> str | None:
        return normalize_email(value)

    @field_validator("query")
    @classmethod
    def validate_trimmed_non_empty(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Query must not be empty or whitespace-only.")
        return trimmed

    @field_validator("idempotency_key")
    @classmethod
    def normalize_idempotency_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("idempotency_key must not be blank when provided.")
        return trimmed


class SupportRequirementItem(StrictBaseModel):
    requirement: str = Field(min_length=1, max_length=500)
    evidence_quote: str = Field(min_length=1, max_length=1000)


class ConfirmedFactItem(StrictBaseModel):
    fact: str = Field(min_length=1, max_length=500)
    evidence_quote: str = Field(min_length=1, max_length=1000)


class RelevantDeadlineItem(StrictBaseModel):
    original_deadline_wording: str = Field(min_length=1, max_length=300)
    normalized_date: str | None = None
    evidence_quote: str = Field(min_length=1, max_length=1000)


class MissingInformationItem(StrictBaseModel):
    information_needed: str = Field(min_length=1, max_length=300)
    why_needed: str = Field(min_length=1, max_length=500)
    clarification_question: str = Field(min_length=1, max_length=500)
    blocking_for_approval: bool


class ReviewedMissingInformationItem(MissingInformationItem):
    resolved: bool = False
    resolution_note: str | None = Field(default=None, max_length=1000)


class IntakeExtractionResult(StrictBaseModel):
    """Validated structured output produced by the Groq Intake Agent."""

    is_support_related: bool
    input_clarity: Literal["clear", "partially_clear", "unclear"]
    problem_summary: str = Field(max_length=1500)
    support_requirements: list[SupportRequirementItem] = Field(default_factory=list)
    confirmed_facts: list[ConfirmedFactItem] = Field(default_factory=list)
    relevant_deadlines: list[RelevantDeadlineItem] = Field(default_factory=list)
    missing_information: list[MissingInformationItem] = Field(default_factory=list)


class CaseReviewRequest(StrictBaseModel):
    """Coordinator edits stored in `reviewed_data` without mutating `extracted_data`."""

    problem_summary: str = Field(min_length=1, max_length=1500)
    support_requirements: list[SupportRequirementItem] = Field(default_factory=list)
    confirmed_facts: list[ConfirmedFactItem] = Field(default_factory=list)
    relevant_deadlines: list[RelevantDeadlineItem] = Field(default_factory=list)
    missing_information: list[ReviewedMissingInformationItem] = Field(default_factory=list)
    coordinator_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("problem_summary")
    @classmethod
    def validate_summary(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("problem_summary must not be empty.")
        return trimmed


class ClarificationRequestCreate(StrictBaseModel):
    """Clarification questions recorded by a coordinator (not emailed in Feature 01)."""

    questions: list[str] = Field(min_length=1, max_length=20)
    coordinator_note: str | None = Field(default=None, max_length=2000)

    @field_validator("questions")
    @classmethod
    def validate_questions(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in values:
            trimmed = item.strip()
            if not trimmed:
                raise ValueError("Clarification questions must not contain empty entries.")
            cleaned.append(trimmed)
        if not cleaned:
            raise ValueError("At least one non-empty clarification question is required.")
        return cleaned

    @field_validator("coordinator_note")
    @classmethod
    def normalize_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None


class ApproveCaseRequest(StrictBaseModel):
    """Optional approval note; identity is NEVER accepted from request body."""

    approval_note: str | None = Field(default=None, max_length=1000)


class CaseActivityResponse(StrictBaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    event_type: str
    actor_type: str
    actor_id: str | None
    event_metadata: dict[str, Any]
    created_at: datetime


class ClarificationRequestResponse(StrictBaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    questions: list[str]
    coordinator_note: str | None
    status: str
    email_sent: bool = False
    created_at: datetime
    updated_at: datetime


class CaseResponse(StrictBaseModel):
    id: uuid.UUID
    original_query: str
    extracted_data: IntakeExtractionResult
    reviewed_data: CaseReviewRequest | None = None
    status: str
    model_provider: str
    model_name: str
    prompt_version: str
    idempotency_key: str | None = None
    created_at: datetime
    updated_at: datetime
    approved_at: datetime | None = None
    approved_by: str | None = None
    activities: list[CaseActivityResponse] = Field(default_factory=list)
    clarification_requests: list[ClarificationRequestResponse] = Field(
        default_factory=list
    )


class CaseSummaryListItem(StrictBaseModel):
    """Lightweight summary item returned by GET /api/v1/cases for the workspace selector."""

    caseId: uuid.UUID
    title: str | None = None
    statusLabel: str
    currentStage: Literal["intake", "permissions", "routing", "follow-through"]
    updatedAt: datetime | None = None


EXTRACTION_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "is_support_related",
        "input_clarity",
        "problem_summary",
        "support_requirements",
        "confirmed_facts",
        "relevant_deadlines",
        "missing_information",
    ],
    "properties": {
        "is_support_related": {"type": "boolean"},
        "input_clarity": {
            "type": "string",
            "enum": ["clear", "partially_clear", "unclear"],
        },
        "problem_summary": {"type": "string"},
        "support_requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["requirement", "evidence_quote"],
                "properties": {
                    "requirement": {"type": "string"},
                    "evidence_quote": {"type": "string"},
                },
            },
        },
        "confirmed_facts": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["fact", "evidence_quote"],
                "properties": {
                    "fact": {"type": "string"},
                    "evidence_quote": {"type": "string"},
                },
            },
        },
        "relevant_deadlines": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "original_deadline_wording",
                    "normalized_date",
                    "evidence_quote",
                ],
                "properties": {
                    "original_deadline_wording": {"type": "string"},
                    "normalized_date": {
                        "anyOf": [{"type": "string"}, {"type": "null"}]
                    },
                    "evidence_quote": {"type": "string"},
                },
            },
        },
        "missing_information": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "information_needed",
                    "why_needed",
                    "clarification_question",
                    "blocking_for_approval",
                ],
                "properties": {
                    "information_needed": {"type": "string"},
                    "why_needed": {"type": "string"},
                    "clarification_question": {"type": "string"},
                    "blocking_for_approval": {"type": "boolean"},
                },
            },
        },
    },
}
