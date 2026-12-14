from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthenticatedActor, require_roles
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import get_db_session
from app.schemas.journey import (
    ActionUpdateRequest,
    DepartmentViewResponse,
    JourneyResponse,
    RoadmapApprovalRequest,
    SharingApprovalRequest,
    SharingDecisionRequest,
    SharingPreviewRequest,
    StudentContactRequest,
    StudentContactResponse,
)
from app.services import journey_workflow as workflow
from app.services.journey_engine import JourneyEngine

router = APIRouter(prefix="/cases/{case_id}", tags=["student journey"])

# Only the student can choose, approve or withdraw. Coordinators can look.
student_only = require_roles("student")
student_or_staff = require_roles("student", "coordinator", "administrator")
staff_only = require_roles("coordinator", "administrator")
officer_only = require_roles("department_officer")


def get_journey_engine(settings: Settings = Depends(get_settings)) -> JourneyEngine:
    return JourneyEngine(settings=settings)


async def block_superseded_workflow(
    request: Request, session: AsyncSession = Depends(get_db_session)
) -> None:
    """Once a student decides here, the earlier staff workflow cannot share or act on the case.

    Its records stay intact. Without this, an older approval could still expose information
    to a department the student has since refused.
    """
    raw_case, raw_plan = (request.path_params.get(k) for k in ("case_id", "plan_id"))
    if (raw_case is None and raw_plan is None) or "/documents" in request.url.path:
        return
    try:
        case_id = uuid.UUID(raw_case) if raw_case else None
        plan_id = uuid.UUID(raw_plan) if raw_plan else None
    except ValueError:
        return  # The endpoint's own validation reports the malformed id.
    if await workflow.has_journey_decision(session, case_id=case_id, plan_id=plan_id):
        raise AppError(
            code="case_uses_student_journey",
            message="This case now follows the student's own sharing choices.",
            status_code=status.HTTP_409_CONFLICT,
        )


@router.get("/journey", response_model=JourneyResponse)
async def read_journey(
    case_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(student_or_staff),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> JourneyResponse:
    return await workflow.get_journey(session, case_id, actor, settings)


@router.post("/journey/recommendations", response_model=JourneyResponse)
async def recommend(
    case_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(student_only),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    engine: JourneyEngine = Depends(get_journey_engine),
) -> JourneyResponse:
    await workflow.recommend_departments(session, case_id, actor, engine)
    return await workflow.get_journey(session, case_id, actor, settings)


@router.post("/journey/sharing-preview", response_model=JourneyResponse)
async def preview(
    case_id: uuid.UUID,
    payload: SharingPreviewRequest,
    actor: AuthenticatedActor = Depends(student_only),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    engine: JourneyEngine = Depends(get_journey_engine),
) -> JourneyResponse:
    await workflow.preview_sharing(session, case_id, actor, engine, payload.departmentIds)
    return await workflow.get_journey(session, case_id, actor, settings)


@router.post("/journey/sharing-decisions", response_model=JourneyResponse)
async def decide(
    case_id: uuid.UUID,
    payload: SharingDecisionRequest,
    actor: AuthenticatedActor = Depends(student_only),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> JourneyResponse:
    await workflow.decide_sharing(
        session,
        case_id,
        actor,
        department_id=payload.departmentId,
        decision=payload.decision,
        proposal_hash=payload.proposalHash,
    )
    return await workflow.get_journey(session, case_id, actor, settings)


@router.post("/journey/sharing-approval", response_model=JourneyResponse)
async def approve_sharing(
    case_id: uuid.UUID,
    payload: SharingApprovalRequest,
    actor: AuthenticatedActor = Depends(student_only),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> JourneyResponse:
    await workflow.approve_sharing(session, case_id, actor, payload.planId)
    return await workflow.get_journey(session, case_id, actor, settings)


@router.post("/journey/restart", response_model=JourneyResponse)
async def restart(
    case_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(student_only),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> JourneyResponse:
    await workflow.restart_sharing(session, case_id, actor)
    return await workflow.get_journey(session, case_id, actor, settings)


@router.post("/journey/roadmap", response_model=JourneyResponse)
async def roadmap(
    case_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(student_only),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    engine: JourneyEngine = Depends(get_journey_engine),
) -> JourneyResponse:
    await workflow.generate_roadmap(session, case_id, actor, engine)
    return await workflow.get_journey(session, case_id, actor, settings)


@router.post("/journey/roadmap-approval", response_model=JourneyResponse)
async def approve_roadmap(
    case_id: uuid.UUID,
    payload: RoadmapApprovalRequest,
    actor: AuthenticatedActor = Depends(student_only),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> JourneyResponse:
    await workflow.approve_roadmap(
        session,
        case_id,
        actor,
        settings,
        roadmap_id=payload.roadmapId,
        plan_hash=payload.planHash,
    )
    return await workflow.get_journey(session, case_id, actor, settings)


@router.post("/journey/outcome", response_model=JourneyResponse)
async def outcome(
    case_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(student_only),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    engine: JourneyEngine = Depends(get_journey_engine),
) -> JourneyResponse:
    await workflow.ensure_outcome(session, case_id, actor, engine)
    return await workflow.get_journey(session, case_id, actor, settings)


@router.post("/journey/outcome/email", response_model=JourneyResponse)
async def email_outcome(
    case_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(student_only),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    engine: JourneyEngine = Depends(get_journey_engine),
) -> JourneyResponse:
    await workflow.email_outcome(session, case_id, actor, engine, settings)
    return await workflow.get_journey(session, case_id, actor, settings)


# --- Staff only: never called by the student's three screens ---


@router.get("/student-contact", response_model=StudentContactResponse)
async def read_contact(
    case_id: uuid.UUID,
    _: AuthenticatedActor = Depends(staff_only),
    session: AsyncSession = Depends(get_db_session),
) -> StudentContactResponse:
    return await workflow.get_student_contact(session, case_id)


@router.put("/student-contact", response_model=StudentContactResponse)
async def save_contact(
    case_id: uuid.UUID,
    payload: StudentContactRequest,
    actor: AuthenticatedActor = Depends(staff_only),
    session: AsyncSession = Depends(get_db_session),
) -> StudentContactResponse:
    return await workflow.save_student_contact(session, case_id, actor, payload)


@router.get("/journey/department-view", response_model=DepartmentViewResponse)
async def department_view(
    case_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(officer_only),
    session: AsyncSession = Depends(get_db_session),
) -> DepartmentViewResponse:
    return await workflow.get_department_view(session, case_id, actor)


@router.post("/journey/actions/{action_id}/updates", response_model=DepartmentViewResponse)
async def update_action(
    case_id: uuid.UUID,
    action_id: uuid.UUID,
    payload: ActionUpdateRequest,
    actor: AuthenticatedActor = Depends(officer_only),
    session: AsyncSession = Depends(get_db_session),
) -> DepartmentViewResponse:
    await workflow.record_action_update(session, case_id, actor, action_id, payload)
    return await workflow.get_department_view(session, case_id, actor)
