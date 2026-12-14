from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CoordinatorIdentity, get_current_coordinator
from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.schemas.intake import (
    ApproveCaseRequest,
    CaseResponse,
    CaseReviewRequest,
    CaseSummaryListItem,
    ClarificationRequestCreate,
    ClarificationRequestResponse,
    IntakeRequest,
)
from app.services.groq_intake import GroqIntakeService
from app.services.intake_workflow import (
    approve_intake_case,
    create_intake_case,
    list_cases,
    record_clarification_request,
    retrieve_case,
    save_case_review,
)

router = APIRouter(tags=["intake"])


def get_groq_intake_service(
    settings: Settings = Depends(get_settings),
) -> GroqIntakeService:
    return GroqIntakeService(settings=settings)


@router.post(
    "/intake",
    response_model=CaseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Extract, validate, and persist a new student support intake case",
)
async def submit_intake(
    payload: IntakeRequest,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    session: AsyncSession = Depends(get_db_session),
    intake_service: GroqIntakeService = Depends(get_groq_intake_service),
    settings: Settings = Depends(get_settings),
) -> CaseResponse:
    case_response, is_replay = await create_intake_case(
        session=session,
        intake_service=intake_service,
        settings=settings,
        payload=payload,
        header_idempotency_key=idempotency_key,
    )
    if is_replay:
        response.status_code = status.HTTP_200_OK
    return case_response


@router.get(
    "/cases",
    response_model=list[CaseSummaryListItem],
    summary="List persisted student support cases for the workspace selector",
)
async def get_cases(
    session: AsyncSession = Depends(get_db_session),
) -> list[CaseSummaryListItem]:
    return await list_cases(session=session)


@router.get(
    "/cases/{case_id}",
    response_model=CaseResponse,
    summary="Retrieve a persisted intake case with extraction, review edits, and activity",
)
async def get_case(
    case_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
) -> CaseResponse:
    return await retrieve_case(session=session, case_id=case_id)


@router.patch(
    "/cases/{case_id}/review",
    response_model=CaseResponse,
    summary="Save coordinator review edits without mutating original query or LLM extraction",
)
async def review_case(
    case_id: uuid.UUID,
    payload: CaseReviewRequest,
    session: AsyncSession = Depends(get_db_session),
) -> CaseResponse:
    return await save_case_review(
        session=session,
        case_id=case_id,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/clarification-requests",
    response_model=ClarificationRequestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record coordinator-reviewed clarification questions (no email dispatch)",
)
async def create_clarification(
    case_id: uuid.UUID,
    payload: ClarificationRequestCreate,
    session: AsyncSession = Depends(get_db_session),
) -> ClarificationRequestResponse:
    return await record_clarification_request(
        session=session,
        case_id=case_id,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/approve",
    response_model=CaseResponse,
    summary="Approve a verified intake case for Feature 02 using trusted coordinator auth",
)
async def approve_case(
    case_id: uuid.UUID,
    payload: ApproveCaseRequest | None = None,
    coordinator: CoordinatorIdentity = Depends(get_current_coordinator),
    session: AsyncSession = Depends(get_db_session),
) -> CaseResponse:
    return await approve_intake_case(
        session=session,
        case_id=case_id,
        coordinator=coordinator,
        payload=payload,
    )
