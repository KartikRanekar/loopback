from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthenticatedActor, require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.schemas.follow_through import (
    AlternativeProposalCreateRequest,
    AlternativeProposalReviewRequest,
    CaseClosureRequest,
    EmailDispatchRecordSchema,
    FollowThroughWorkspaceResponse,
    HandoffAcknowledgeRequest,
    HandoffProgressUpdateRequest,
    HandoffVerifyOutcomeRequest,
    ManualDeliveryRequest,
    PrepareReferralsRequest,
    ResolutionReportUpdateRequest,
    SendReferralRequest,
    StudentNotificationRecordRequest,
)
from app.services.follow_through_workflow import (
    approve_case_closure,
    get_follow_through_workspace,
    prepare_handoff_followup,
    prepare_referrals_from_plan,
    propose_alternative_routing,
    record_handoff_acknowledgment,
    record_manual_delivery,
    record_student_notification,
    review_alternative_routing,
    send_communication_email,
    send_referral,
    update_handoff_progress,
    update_resolution_report_draft,
    verify_handoff_outcome,
)

router = APIRouter(tags=["follow-through"])


@router.get(
    "/cases/{case_id}/follow-through",
    response_model=FollowThroughWorkspaceResponse,
    summary="Retrieve Feature 04 follow-through handoffs, timeline, emails, and outcome",
)
async def get_case_follow_through(
    case_id: uuid.UUID,
    _: AuthenticatedActor = Depends(
        require_roles("coordinator", "administrator", "department_officer")
    ),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


@router.post(
    "/cases/{case_id}/follow-through/prepare",
    response_model=FollowThroughWorkspaceResponse,
    status_code=status.HTTP_200_OK,
    summary="Idempotently prepare departmental referrals from an approved Feature 03 plan",
)
async def post_prepare_referrals(
    case_id: uuid.UUID,
    payload: PrepareReferralsRequest | None = None,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await prepare_referrals_from_plan(
        session=session,
        case_id=case_id,
        actor=actor,
        settings=settings,
        payload=payload or PrepareReferralsRequest(),
    )


@router.post(
    "/cases/{case_id}/follow-through/handoffs/{handoff_id}/send",
    response_model=FollowThroughWorkspaceResponse,
    summary="Dispatch a permission-filtered referral via configured email provider",
)
async def post_send_referral(
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    payload: SendReferralRequest | None = None,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await send_referral(
        session=session,
        case_id=case_id,
        handoff_id=handoff_id,
        actor=actor,
        settings=settings,
        recipient_email=payload.recipient_email if payload else None,
    )


@router.post(
    "/cases/{case_id}/follow-through/handoffs/{handoff_id}/manual-delivery",
    response_model=FollowThroughWorkspaceResponse,
    summary="Explicitly record verified manual/alternative referral delivery",
)
async def post_manual_delivery(
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    payload: ManualDeliveryRequest,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await record_manual_delivery(
        session=session,
        case_id=case_id,
        handoff_id=handoff_id,
        actor=actor,
        settings=settings,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/follow-through/handoffs/{handoff_id}/acknowledge",
    response_model=FollowThroughWorkspaceResponse,
    summary="Record departmental acceptance or decline (department_officer only)",
)
async def post_acknowledge_handoff(
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    payload: HandoffAcknowledgeRequest,
    actor: AuthenticatedActor = Depends(require_roles("department_officer")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await record_handoff_acknowledgment(
        session=session,
        case_id=case_id,
        handoff_id=handoff_id,
        actor=actor,
        settings=settings,
        payload=payload,
    )


@router.patch(
    "/cases/{case_id}/follow-through/handoffs/{handoff_id}/progress",
    response_model=FollowThroughWorkspaceResponse,
    summary="Update departmental task progress or submit completion (department_officer only)",
)
async def patch_handoff_progress(
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    payload: HandoffProgressUpdateRequest,
    actor: AuthenticatedActor = Depends(require_roles("department_officer")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await update_handoff_progress(
        session=session,
        case_id=case_id,
        handoff_id=handoff_id,
        actor=actor,
        settings=settings,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/follow-through/handoffs/{handoff_id}/verify",
    response_model=FollowThroughWorkspaceResponse,
    summary="Coordinator verification or rejection of reported departmental outcome",
)
async def post_verify_handoff_outcome(
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    payload: HandoffVerifyOutcomeRequest,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await verify_handoff_outcome(
        session=session,
        case_id=case_id,
        handoff_id=handoff_id,
        actor=actor,
        settings=settings,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/follow-through/handoffs/{handoff_id}/follow-up",
    response_model=FollowThroughWorkspaceResponse,
    summary="Prepare a follow-up reminder for coordinator review",
)
async def post_handoff_followup(
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await prepare_handoff_followup(
        session=session,
        case_id=case_id,
        handoff_id=handoff_id,
        actor=actor,
        settings=settings,
    )


@router.post(
    "/cases/{case_id}/follow-through/handoffs/{handoff_id}/alternative-proposals",
    response_model=FollowThroughWorkspaceResponse,
    summary="Propose alternative departmental routing for coordinator review",
)
async def post_propose_alternative_routing(
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    payload: AlternativeProposalCreateRequest,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await propose_alternative_routing(
        session=session,
        case_id=case_id,
        handoff_id=handoff_id,
        actor=actor,
        settings=settings,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/follow-through/handoffs/{handoff_id}/alternative-routing",
    response_model=FollowThroughWorkspaceResponse,
    summary="Coordinator approval or rejection of an alternative routing proposal",
)
async def post_review_alternative_routing(
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    payload: AlternativeProposalReviewRequest,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await review_alternative_routing(
        session=session,
        case_id=case_id,
        handoff_id=handoff_id,
        actor=actor,
        settings=settings,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/follow-through/emails/{email_id}/send",
    response_model=EmailDispatchRecordSchema,
    summary="Send a prepared communication via the configured backend email provider",
)
async def post_send_communication_email(
    case_id: uuid.UUID,
    email_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> EmailDispatchRecordSchema:
    return await send_communication_email(
        session=session,
        case_id=case_id,
        email_id=email_id,
        actor=actor,
        settings=settings,
    )


@router.patch(
    "/cases/{case_id}/follow-through/resolution-report",
    response_model=FollowThroughWorkspaceResponse,
    summary="Save coordinator edits to the final resolution report draft",
)
async def patch_resolution_report(
    case_id: uuid.UUID,
    payload: ResolutionReportUpdateRequest,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await update_resolution_report_draft(
        session=session,
        case_id=case_id,
        actor=actor,
        settings=settings,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/follow-through/student-notification",
    response_model=FollowThroughWorkspaceResponse,
    summary="Explicitly record manual/alternative student notification delivery",
)
async def post_record_student_notification(
    case_id: uuid.UUID,
    payload: StudentNotificationRecordRequest,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await record_student_notification(
        session=session,
        case_id=case_id,
        actor=actor,
        settings=settings,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/follow-through/close",
    response_model=FollowThroughWorkspaceResponse,
    summary="Approve final case closure after verifying all departmental outcomes",
)
async def post_close_case(
    case_id: uuid.UUID,
    payload: CaseClosureRequest,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> FollowThroughWorkspaceResponse:
    return await approve_case_closure(
        session=session,
        case_id=case_id,
        actor=actor,
        settings=settings,
        outcome_notes=payload.outcomeNotes,
    )
