from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import CoordinatorIdentity
from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import Case, CaseActivity, CaseClarificationRequest
from app.schemas.intake import (
    ApproveCaseRequest,
    CaseActivityResponse,
    CaseResponse,
    CaseReviewRequest,
    CaseSummaryListItem,
    ClarificationRequestCreate,
    ClarificationRequestResponse,
    IntakeExtractionResult,
    IntakeRequest,
)
from app.services.groq_intake import GroqIntakeService


def _serialize_activity(activity: CaseActivity) -> CaseActivityResponse:
    return CaseActivityResponse(
        id=activity.id,
        case_id=activity.case_id,
        event_type=activity.event_type,
        actor_type=activity.actor_type,
        actor_id=activity.actor_id,
        event_metadata=activity.event_metadata or {},
        created_at=activity.created_at,
    )


def _serialize_clarification(
    item: CaseClarificationRequest,
) -> ClarificationRequestResponse:
    return ClarificationRequestResponse(
        id=item.id,
        case_id=item.case_id,
        questions=list(item.questions or []),
        coordinator_note=item.coordinator_note,
        status=item.status,
        email_sent=False,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _serialize_case(case: Case) -> CaseResponse:
    reviewed_model = (
        CaseReviewRequest.model_validate(case.reviewed_data)
        if case.reviewed_data is not None
        else None
    )
    return CaseResponse(
        id=case.id,
        original_query=case.original_query,
        extracted_data=IntakeExtractionResult.model_validate(case.extracted_data),
        reviewed_data=reviewed_model,
        status=case.status,
        model_provider=case.model_provider,
        model_name=case.model_name,
        prompt_version=case.prompt_version,
        idempotency_key=case.idempotency_key,
        created_at=case.created_at,
        updated_at=case.updated_at,
        approved_at=case.approved_at,
        approved_by=case.approved_by,
        activities=[_serialize_activity(act) for act in case.activities],
        clarification_requests=[
            _serialize_clarification(req) for req in case.clarification_requests
        ],
    )


async def _load_case_with_relations(
    session: AsyncSession, case_id: uuid.UUID
) -> Case | None:
    stmt = (
        select(Case)
        .where(Case.id == case_id)
        .options(
            selectinload(Case.activities),
            selectinload(Case.clarification_requests),
        )
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def _load_case_by_idempotency_key(
    session: AsyncSession, idempotency_key: str
) -> Case | None:
    stmt = (
        select(Case)
        .where(Case.idempotency_key == idempotency_key)
        .options(
            selectinload(Case.activities),
            selectinload(Case.clarification_requests),
        )
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def create_intake_case(
    *,
    session: AsyncSession,
    intake_service: GroqIntakeService,
    settings: Settings,
    payload: IntakeRequest,
    header_idempotency_key: str | None = None,
) -> tuple[CaseResponse, bool]:
    """Run extraction, validation, and atomic DB persistence for POST /api/v1/intake.

    Returns (CaseResponse, is_idempotent_replay).
    """
    if len(payload.query) > settings.intake_max_query_length:
        raise AppError(
            code="invalid_input",
            message=(
                f"Query exceeds maximum allowed length of "
                f"{settings.intake_max_query_length} characters."
            ),
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    effective_idempotency_key = (
        (header_idempotency_key or "").strip() or payload.idempotency_key or None
    )

    if effective_idempotency_key is not None:
        if len(effective_idempotency_key) > 128:
            raise AppError(
                code="invalid_input",
                message="Idempotency-Key must be 128 characters or fewer.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        try:
            existing = await _load_case_by_idempotency_key(
                session, effective_idempotency_key
            )
        except SQLAlchemyError as exc:
            raise AppError(
                code="database_unavailable",
                message="Unable to verify case idempotency in the database.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc

        if existing is not None:
            if existing.original_query != payload.query:
                raise AppError(
                    code="idempotency_conflict",
                    message=(
                        "Idempotency key has already been used for a different query."
                    ),
                    status_code=status.HTTP_409_CONFLICT,
                )
            return _serialize_case(existing), True

    outcome = await intake_service.extract_and_validate(payload.query)

    if not outcome.extraction.is_support_related:
        raise AppError(
            code="query_not_support_related",
            message=(
                "Submitted input does not appear to be a student-support request; "
                "no case was created."
            ),
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details={
                "is_support_related": False,
                "input_clarity": outcome.extraction.input_clarity,
                "problem_summary": outcome.extraction.problem_summary,
            },
        )

    case_id = uuid.uuid4()
    new_case = Case(
        id=case_id,
        original_query=payload.query,
        extracted_data=outcome.extraction.model_dump(mode="json"),
        reviewed_data=None,
        status="extracted",
        model_provider=outcome.model_provider,
        model_name=outcome.model_name,
        prompt_version=outcome.prompt_version,
        idempotency_key=effective_idempotency_key,
        student_email=payload.student_email,
    )

    created_activity = CaseActivity(
        case_id=case_id,
        event_type="case_created",
        actor_type="system",
        actor_id=None,
        event_metadata={
            "query_length": len(payload.query),
            "has_idempotency_key": effective_idempotency_key is not None,
        },
    )
    extracted_activity = CaseActivity(
        case_id=case_id,
        event_type="extraction_completed",
        actor_type="llm_agent",
        actor_id=outcome.model_name,
        event_metadata={
            "model_provider": outcome.model_provider,
            "prompt_version": outcome.prompt_version,
            "attempts_used": outcome.attempts_used,
            "input_clarity": outcome.extraction.input_clarity,
            "support_requirements_count": len(outcome.extraction.support_requirements),
            "confirmed_facts_count": len(outcome.extraction.confirmed_facts),
            "deadlines_count": len(outcome.extraction.relevant_deadlines),
            "missing_information_count": len(outcome.extraction.missing_information),
        },
    )

    try:
        session.add(new_case)
        session.add(created_activity)
        session.add(extracted_activity)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if effective_idempotency_key is not None:
            replayed = await _load_case_by_idempotency_key(
                session, effective_idempotency_key
            )
            if replayed is not None and replayed.original_query == payload.query:
                return _serialize_case(replayed), True
            raise AppError(
                code="idempotency_conflict",
                message="Idempotency key has already been used for a different query.",
                status_code=status.HTTP_409_CONFLICT,
            ) from exc
        raise AppError(
            code="database_unavailable",
            message="Database constraint prevented saving the support case.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ) from exc
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist the support case to the database.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    saved_case = await _load_case_with_relations(session, case_id)
    if saved_case is None:
        raise AppError(
            code="database_unavailable",
            message="Support case could not be reloaded after commit.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    return _serialize_case(saved_case), False


async def retrieve_case(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
) -> CaseResponse:
    try:
        case = await _load_case_with_relations(session, case_id)
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Failed to retrieve case from the database.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if case is None:
        raise AppError(
            code="case_not_found",
            message=f"Case '{case_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    return _serialize_case(case)


async def save_case_review(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    payload: CaseReviewRequest,
) -> CaseResponse:
    try:
        case = await _load_case_with_relations(session, case_id)
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Failed to load case for review.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if case is None:
        raise AppError(
            code="case_not_found",
            message=f"Case '{case_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if case.status == "approved_for_feature_02":
        raise AppError(
            code="invalid_case_state",
            message="Approved cases cannot be edited in Feature 01 review.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(UTC)
    case.reviewed_data = payload.model_dump(mode="json")
    case.status = "in_review"
    case.updated_at = now

    review_activity = CaseActivity(
        case_id=case.id,
        event_type="review_saved",
        actor_type="coordinator",
        actor_id=None,
        event_metadata={
            "support_requirements_count": len(payload.support_requirements),
            "confirmed_facts_count": len(payload.confirmed_facts),
            "deadlines_count": len(payload.relevant_deadlines),
            "missing_information_count": len(payload.missing_information),
            "unresolved_blocking_count": sum(
                1
                for item in payload.missing_information
                if item.blocking_for_approval and not item.resolved
            ),
        },
    )

    try:
        session.add(review_activity)
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to save coordinator review edits.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    updated_case = await _load_case_with_relations(session, case.id)
    if updated_case is None:
        raise AppError(
            code="database_unavailable",
            message="Case could not be reloaded after saving review.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    return _serialize_case(updated_case)


async def record_clarification_request(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    payload: ClarificationRequestCreate,
) -> ClarificationRequestResponse:
    try:
        case = await _load_case_with_relations(session, case_id)
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Failed to load case for clarification request.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if case is None:
        raise AppError(
            code="case_not_found",
            message=f"Case '{case_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if case.status == "approved_for_feature_02":
        raise AppError(
            code="invalid_case_state",
            message="Cannot request clarification for an already approved case.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(UTC)
    clarification = CaseClarificationRequest(
        id=uuid.uuid4(),
        case_id=case.id,
        questions=payload.questions,
        coordinator_note=payload.coordinator_note,
        status="recorded",
    )
    case.status = "awaiting_clarification"
    case.updated_at = now

    activity = CaseActivity(
        case_id=case.id,
        event_type="clarification_requested",
        actor_type="coordinator",
        actor_id=None,
        event_metadata={
            "clarification_id": str(clarification.id),
            "questions_count": len(payload.questions),
            "email_dispatched": False,
        },
    )

    try:
        session.add(clarification)
        session.add(activity)
        await session.commit()
        await session.refresh(clarification)
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist clarification request.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return _serialize_clarification(clarification)


def _extract_unresolved_blocking_items(
    extracted_data: dict[str, Any],
    reviewed_data: dict[str, Any] | None,
) -> list[str]:
    source = reviewed_data if reviewed_data is not None else extracted_data
    missing_items = source.get("missing_information") or []
    unresolved: list[str] = []
    for item in missing_items:
        if not isinstance(item, dict):
            continue
        is_blocking = bool(item.get("blocking_for_approval"))
        is_resolved = bool(item.get("resolved", False))
        if is_blocking and not is_resolved:
            label = str(item.get("information_needed") or "Unspecified blocking item")
            unresolved.append(label)
    return unresolved


async def approve_intake_case(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    coordinator: CoordinatorIdentity,
    payload: ApproveCaseRequest | None = None,
) -> CaseResponse:
    try:
        case = await _load_case_with_relations(session, case_id)
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Failed to load case for approval.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if case is None:
        raise AppError(
            code="case_not_found",
            message=f"Case '{case_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if case.status == "approved_for_feature_02":
        raise AppError(
            code="invalid_case_state",
            message="Case has already been approved for Feature 02.",
            status_code=status.HTTP_409_CONFLICT,
        )

    if case.status not in {"extracted", "in_review", "awaiting_clarification"}:
        raise AppError(
            code="invalid_case_state",
            message=f"Case in status '{case.status}' cannot be approved.",
            status_code=status.HTTP_409_CONFLICT,
        )

    unresolved_blocking = _extract_unresolved_blocking_items(
        case.extracted_data,
        case.reviewed_data,
    )
    if unresolved_blocking:
        raise AppError(
            code="invalid_case_state",
            message=(
                "Cannot approve case while blocking missing information remains unresolved."
            ),
            status_code=status.HTTP_409_CONFLICT,
            details={"unresolved_blocking_items": unresolved_blocking},
        )

    now = datetime.now(UTC)
    case.status = "approved_for_feature_02"
    case.approved_at = now
    case.approved_by = coordinator.actor_id
    case.updated_at = now

    approval_activity = CaseActivity(
        case_id=case.id,
        event_type="case_approved",
        actor_type=coordinator.actor_type,
        actor_id=coordinator.actor_id,
        event_metadata={
            "auth_mode": coordinator.auth_mode,
            "is_authenticated": coordinator.is_authenticated,
            "has_approval_note": bool(payload and payload.approval_note),
            "target_next_stage": "feature_02_permissions",
        },
    )

    try:
        session.add(approval_activity)
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist case approval.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    approved_case = await _load_case_with_relations(session, case.id)
    if approved_case is None:
        raise AppError(
            code="database_unavailable",
            message="Case could not be reloaded after approval.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    return _serialize_case(approved_case)


_STATUS_LABELS: dict[str, str] = {
    "extracted": "Extracted",
    "in_review": "In Review",
    "awaiting_clarification": "Awaiting Clarification",
    "approved_for_feature_02": "Ready for support",
}


async def list_cases(session: AsyncSession) -> list[CaseSummaryListItem]:
    """Return persisted cases ordered by most recently updated for workspace selection."""
    try:
        res = await session.execute(
            select(Case).order_by(Case.updated_at.desc(), Case.created_at.desc())
        )
        cases = list(res.scalars().all())
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load cases list.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    summaries: list[CaseSummaryListItem] = []
    for case in cases:
        effective = case.reviewed_data or case.extracted_data or {}
        summary_text = str(effective.get("problem_summary") or "").strip()
        title = (
            summary_text[:96] + ("..." if len(summary_text) > 96 else "")
            if summary_text
            else None
        )
        stage: Literal["intake", "permissions", "routing", "follow-through"] = (
            "permissions" if case.status == "approved_for_feature_02" else "intake"
        )
        summaries.append(
            CaseSummaryListItem(
                caseId=case.id,
                title=title,
                statusLabel=_STATUS_LABELS.get(
                    case.status, case.status.replace("_", " ").title()
                ),
                currentStage=stage,
                updatedAt=case.updated_at,
            )
        )
    return summaries
