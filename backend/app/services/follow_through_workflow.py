from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import AuthenticatedActor
from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import Case, CaseActivity
from app.db.models_consent import (
    CaseDocument,
    Consent,
    Department,
    SharingPlan,
    SharingPlanItem,
)
from app.db.models_follow_through import (
    AlternativeRoutingProposal,
    CaseOutcome,
    CommunicationRecord,
    DepartmentalHandoff,
)
from app.db.models_routing import SupportPlan
from app.schemas.follow_through import (
    AlternativeProposalCreateRequest,
    AlternativeProposalReviewRequest,
    AlternativeProposalSchema,
    AuditActorsSchema,
    CaseOutcomeStateType,
    CaseTimelineEventSchema,
    ContinuitySummarySchema,
    DepartmentalHandoffSchema,
    EmailDispatchRecordSchema,
    FollowThroughMetricsSchema,
    FollowThroughWorkspaceResponse,
    HandoffAcknowledgeRequest,
    HandoffProgressUpdateRequest,
    HandoffStatusType,
    HandoffVerifyOutcomeRequest,
    ManualDeliveryRequest,
    PrepareReferralsRequest,
    ResolutionReportDraftSchema,
    ResolutionReportUpdateRequest,
    StudentNotificationRecordRequest,
)
from app.services.email_provider import (
    check_email_provider_configuration,
    dispatch_email_via_provider,
)
from app.services.routing_engine import is_consent_currently_valid

logger = logging.getLogger(__name__)

_ACCEPTANCE_LABELS: dict[str, str] = {
    "draft": "Draft",
    "approved": "Prepared (awaiting dispatch)",
    "sent": "Sent (awaiting acceptance)",
    "awaiting_acceptance": "Awaiting departmental acceptance",
    "accepted": "Accepted by department",
    "in_progress": "In progress",
    "completed_pending_verification": "Completed by department (awaiting verification)",
    "verified": "Outcome verified by coordinator",
    "completed": "Completed (legacy)",
    "declined": "Declined by department",
    "overdue": "Overdue (acknowledgment/action missed)",
    "escalated": "Escalated for coordinator intervention",
}


async def _load_follow_through_context(
    session: AsyncSession,
    case_id: uuid.UUID,
) -> dict[str, Any]:
    try:
        case = (
            await session.execute(select(Case).where(Case.id == case_id))
        ).scalar_one_or_none()
        if case is None:
            raise AppError(
                code="case_not_found",
                message=f"Case '{case_id}' was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        support_plan = (
            await session.execute(
                select(SupportPlan)
                .where(SupportPlan.case_id == case_id)
                .options(selectinload(SupportPlan.tasks))
            )
        ).scalar_one_or_none()

        sharing_plan = (
            await session.execute(
                select(SharingPlan)
                .where(
                    SharingPlan.case_id == case_id,
                    SharingPlan.approved_at.is_not(None),
                )
                .options(
                    selectinload(SharingPlan.items).selectinload(
                        SharingPlanItem.department
                    )
                )
                .order_by(SharingPlan.approved_at.desc(), SharingPlan.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

        consent = (
            await session.execute(
                select(Consent)
                .where(Consent.case_id == case_id)
                .order_by(Consent.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

        documents = list(
            (
                await session.execute(
                    select(CaseDocument).where(CaseDocument.case_id == case_id)
                )
            )
            .scalars()
            .all()
        )

        handoffs = list(
            (
                await session.execute(
                    select(DepartmentalHandoff)
                    .where(DepartmentalHandoff.case_id == case_id)
                    .options(
                        selectinload(DepartmentalHandoff.department),
                        selectinload(DepartmentalHandoff.proposals).selectinload(
                            AlternativeRoutingProposal.target_department
                        ),
                    )
                    .order_by(DepartmentalHandoff.created_at.asc())
                )
            )
            .scalars()
            .all()
        )

        emails = list(
            (
                await session.execute(
                    select(CommunicationRecord)
                    .where(CommunicationRecord.case_id == case_id)
                    .order_by(CommunicationRecord.created_at.desc())
                )
            )
            .scalars()
            .all()
        )

        outcome = (
            await session.execute(
                select(CaseOutcome).where(CaseOutcome.case_id == case_id)
            )
        ).scalar_one_or_none()

        activities = list(
            (
                await session.execute(
                    select(CaseActivity)
                    .where(CaseActivity.case_id == case_id)
                    .order_by(CaseActivity.created_at.asc())
                )
            )
            .scalars()
            .all()
        )
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load follow-through records from PostgreSQL.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return {
        "case": case,
        "support_plan": support_plan,
        "sharing_plan": sharing_plan,
        "consent": consent,
        "documents": documents,
        "handoffs": handoffs,
        "emails": emails,
        "outcome": outcome,
        "activities": activities,
    }


def _authorized_sharing_items(
    case: Case,
    sharing_plan: SharingPlan | None,
    consent: Consent | None,
) -> tuple[bool, str | None, dict[uuid.UUID, SharingPlanItem]]:
    if case.status != "approved_for_feature_02":
        return False, f"Case status '{case.status}' is not approved.", {}
    if sharing_plan is None or sharing_plan.approved_at is None:
        return False, "No approved Feature 02 sharing plan exists.", {}
    consent_ok, consent_reason = is_consent_currently_valid(consent)
    if not consent_ok:
        return False, consent_reason, {}

    items_map: dict[uuid.UUID, SharingPlanItem] = {}
    for item in sharing_plan.items or []:
        if item.authorization_status in {"authorized", "partially_authorized"}:
            items_map[item.department_id] = item
    return True, None, items_map


def _build_filtered_referral_body(
    *,
    case_id: uuid.UUID,
    dept_name: str,
    task_summary: str,
    item: SharingPlanItem | None,
) -> str:
    if item is None:
        return (
            f"Case {case_id} referral for {dept_name}: {task_summary}\n"
            "[No authorized payload available — Feature 02 sharing permission missing.]"
        )
    permitted_lines = [
        f"- {cat.replace('_', ' ')}: {item.filtered_payload.get(cat, 'Authorized')}"
        for cat in (item.permitted_categories or [])
    ]
    note_line = (
        f"\nCoordinator note: {item.coordinator_note}" if item.coordinator_note else ""
    )
    return (
        f"LOOPBACK Permission-Filtered Referral\n"
        f"Case ID: {case_id}\n"
        f"Recipient Department: {dept_name}\n"
        f"Purpose: {item.requested_purpose.replace('_', ' ')}\n"
        f"Assigned Task: {task_summary}\n"
        f"Permitted Information:\n"
        + ("\n".join(permitted_lines) if permitted_lines else "- Task summary only")
        + note_line
    )


def _authorized_attachments_for_dept(
    documents: list[CaseDocument],
    dept_code: str,
) -> list[str]:
    return [
        f"{d.title} ({d.file_name})"
        for d in documents
        if d.verification_state == "approved"
        and d.file_name
        and (
            not d.required_for_departments
            or dept_code in d.required_for_departments
        )
    ]


def _serialize_email_record(
    rec: CommunicationRecord,
    *,
    provider_configured: bool,
    provider_reason: str | None,
    permission_ok: bool,
    permission_reason: str | None,
) -> EmailDispatchRecordSchema:
    blocked_reason: str | None = None
    can_send = False
    if rec.dispatched_at is not None:
        can_send = False
    elif not permission_ok:
        blocked_reason = permission_reason or "Consent or sharing authorization is blocked."
    elif not provider_configured:
        blocked_reason = provider_reason
    elif not (rec.recipient_address or "").strip():
        blocked_reason = "Recipient email address is not configured for this record."
    else:
        can_send = True

    return EmailDispatchRecordSchema(
        id=str(rec.id),
        category=rec.category,  # type: ignore[arg-type]
        recipientLabel=rec.recipient_label,
        recipientAddress=rec.recipient_address,
        subject=rec.subject,
        bodyPreview=rec.body_preview,
        authorizedAttachments=list(rec.authorized_attachments or []),
        providerDeliveryStatus=rec.provider_delivery_status,
        dispatchedAt=rec.dispatched_at.isoformat() if rec.dispatched_at else None,
        canSend=can_send,
        blockedReason=blocked_reason,
    )


def _compute_effective_status(
    handoff: DepartmentalHandoff,
    now: datetime,
) -> HandoffStatusType:
    if handoff.status in {"sent", "awaiting_acceptance"} and handoff.acknowledgment_deadline:
        dl = (
            handoff.acknowledgment_deadline.replace(tzinfo=UTC)
            if handoff.acknowledgment_deadline.tzinfo is None
            else handoff.acknowledgment_deadline.astimezone(UTC)
        )
        if dl < now:
            return "overdue"
    return handoff.status  # type: ignore[return-value]


def _serialize_workspace(
    ctx: dict[str, Any],
    settings: Settings,
) -> FollowThroughWorkspaceResponse:
    case: Case = ctx["case"]
    support_plan: SupportPlan | None = ctx["support_plan"]
    sharing_plan: SharingPlan | None = ctx["sharing_plan"]
    consent: Consent | None = ctx["consent"]
    handoffs: list[DepartmentalHandoff] = ctx["handoffs"]
    emails: list[CommunicationRecord] = ctx["emails"]
    outcome: CaseOutcome | None = ctx["outcome"]
    activities: list[CaseActivity] = ctx["activities"]

    now = datetime.now(UTC)
    plan_approved = (
        support_plan is not None
        and support_plan.plan_status == "approved_for_feature_04"
        and support_plan.approved_at is not None
    )
    perm_ok, perm_reason, sharing_items = _authorized_sharing_items(
        case, sharing_plan, consent
    )
    provider_ok, provider_reason = check_email_provider_configuration(settings)

    serialized_handoffs: list[DepartmentalHandoffSchema] = []
    effective_statuses: list[HandoffStatusType] = []
    pending_proposals_count = 0
    approved_alt_handoff_ids: set[uuid.UUID] = set()

    for h in handoffs:
        eff_status = _compute_effective_status(h, now)
        effective_statuses.append(eff_status)
        item = sharing_items.get(h.department_id)
        dept_perm_ok = perm_ok and item is not None

        latest_prop = h.proposals[0] if h.proposals else None
        prop_schema: AlternativeProposalSchema | None = None
        if latest_prop is not None:
            if latest_prop.status == "pending_review":
                pending_proposals_count += 1
            if latest_prop.status == "approved":
                approved_alt_handoff_ids.add(h.id)
            target_name = (
                latest_prop.target_department.department_name
                if latest_prop.target_department
                else "Department"
            )
            prop_schema = AlternativeProposalSchema(
                id=str(latest_prop.id),
                targetDepartmentName=target_name,
                rationale=latest_prop.rationale,
                status=latest_prop.status,  # type: ignore[arg-type]
            )

        serialized_handoffs.append(
            DepartmentalHandoffSchema(
                id=str(h.id),
                departmentId=str(h.department_id),
                departmentCode=h.department.department_code if h.department else "",
                departmentName=h.department.department_name if h.department else "Department",
                assignedOwner=h.assigned_owner,
                status=eff_status,
                permissionValidated=dept_perm_ok,
                deliveryConfirmed=h.delivery_confirmed,
                deliveryProviderStatus=h.delivery_provider_status,
                manualDeliveryMethod=h.manual_delivery_method,
                acceptanceStatusLabel=_ACCEPTANCE_LABELS.get(
                    eff_status, eff_status.replace("_", " ").title()
                ),
                acknowledgmentDeadline=(
                    h.acknowledgment_deadline.isoformat()
                    if h.acknowledgment_deadline
                    else None
                ),
                nextAction=h.next_action,
                taskSummary=h.task_summary,
                outcomeNotes=h.outcome_notes,
                outcomeEvidence=list(h.outcome_evidence or []),
                verifiedBy=h.verified_by,
                verifiedAt=h.verified_at.isoformat() if h.verified_at else None,
                verificationNote=h.verification_note,
                declinedReason=h.declined_reason,
                alternativeProposal=prop_schema,
            )
        )

    handoff_by_id = {h.id: h for h in handoffs}
    serialized_emails = []
    for rec in emails:
        rec_perm_ok = perm_ok
        rec_perm_reason = perm_reason
        if rec.handoff_id and rec.handoff_id in handoff_by_id:
            h_obj = handoff_by_id[rec.handoff_id]
            rec_perm_ok = perm_ok and (h_obj.department_id in sharing_items)
            if not rec_perm_ok and not rec_perm_reason:
                rec_perm_reason = "Department sharing authorization is not active."
        serialized_emails.append(
            _serialize_email_record(
                rec,
                provider_configured=provider_ok,
                provider_reason=provider_reason,
                permission_ok=rec_perm_ok,
                permission_reason=rec_perm_reason,
            )
        )

    sent_count = sum(1 for h in handoffs if h.delivery_confirmed)
    accepted_count = sum(
        1
        for st in effective_statuses
        if st
        in {
            "accepted",
            "in_progress",
            "completed_pending_verification",
            "verified",
            "completed",
        }
    )
    awaiting_ack_count = sum(
        1
        for h, st in zip(handoffs, effective_statuses, strict=False)
        if h.delivery_confirmed and st in {"sent", "awaiting_acceptance"}
    )
    overdue_count = sum(1 for st in effective_statuses if st == "overdue")
    completed_count = sum(
        1
        for st in effective_statuses
        if st in {"completed_pending_verification", "verified", "completed"}
    )
    pending_verification_count = sum(
        1 for st in effective_statuses if st == "completed_pending_verification"
    )
    declined_count = sum(1 for st in effective_statuses if st == "declined")
    escalated_count = sum(1 for st in effective_statuses if st == "escalated")
    upcoming_followups_count = sum(
        1
        for rec in emails
        if rec.category == "progress" and rec.dispatched_at is None
    )

    metrics = FollowThroughMetricsSchema(
        referralsPrepared=len(handoffs) if (plan_approved or handoffs) else None,
        referralsSent=sent_count if (plan_approved or handoffs) else None,
        acceptedHandoffs=accepted_count if (plan_approved or handoffs) else None,
        awaitingAck=awaiting_ack_count if (plan_approved or handoffs) else None,
        overdueActions=overdue_count if (plan_approved or handoffs) else None,
        completedTasks=completed_count if (plan_approved or handoffs) else None,
    )

    timeline = [
        CaseTimelineEventSchema(
            id=str(act.id),
            timestamp=act.created_at.isoformat(),
            actor=act.actor_id or act.actor_type,
            action=act.event_type.replace("_", " ").title(),
            result=(
                f"{act.event_type} recorded"
                if not act.event_metadata
                else ", ".join(f"{k}={v}" for k, v in list(act.event_metadata.items())[:3])
            ),
            checkpointKey=act.event_type,
            status=(
                "error"
                if "failed" in act.event_type or "revoked" in act.event_type
                else "warning"
                if "clarification" in act.event_type or "escalat" in act.event_type
                else "completed"
            ),
        )
        for act in activities
    ]

    closure_blocking_reasons: list[str] = []
    if not plan_approved:
        closure_blocking_reasons.append(
            "Feature 03 support plan must be approved before follow-through referrals or closure."
        )
    if not perm_ok and perm_reason:
        closure_blocking_reasons.append(perm_reason)
    if plan_approved and len(handoffs) == 0:
        closure_blocking_reasons.append(
            "Prepare referrals from the approved Feature 03 support plan first."
        )

    unresolved_handoffs = [
        h
        for h, st in zip(handoffs, effective_statuses, strict=False)
        if st != "verified" and not (st == "declined" and h.id in approved_alt_handoff_ids)
    ]
    if unresolved_handoffs:
        closure_blocking_reasons.append(
            f"{len(unresolved_handoffs)} departmental handoff(s) "
            "have not been verified by the coordinator."
        )
    if pending_verification_count > 0:
        closure_blocking_reasons.append(
            f"{pending_verification_count} completed task(s) "
            "await coordinator outcome verification."
        )
    if overdue_count > 0:
        closure_blocking_reasons.append(f"{overdue_count} handoff(s) are overdue.")
    if escalated_count > 0:
        closure_blocking_reasons.append(f"{escalated_count} handoff(s) are escalated.")
    if pending_proposals_count > 0:
        closure_blocking_reasons.append(
            f"{pending_proposals_count} alternative routing proposal(s) await coordinator approval."
        )
    if outcome is None or not (outcome.resolution_outcome or "").strip():
        closure_blocking_reasons.append(
            "Resolution report must be reviewed and populated before case closure."
        )
    student_email_sent = any(
        e.category == "resolution_report" and e.dispatched_at is not None
        for e in emails
    )
    student_manual_ok = bool(outcome and outcome.student_notification_confirmed)
    if not student_email_sent and not student_manual_ok:
        closure_blocking_reasons.append(
            "Student notification must be delivered or an alternative "
            "communication recorded before closure."
        )

    is_closed = (
        outcome is not None
        and outcome.outcome_state == "closed"
        and outcome.is_final_approved
    )
    can_approve_closure = len(closure_blocking_reasons) == 0 and not is_closed

    if is_closed:
        case_outcome_state: CaseOutcomeStateType = "closed"
    elif escalated_count > 0 or overdue_count > 0:
        case_outcome_state = "escalated_open"
    elif can_approve_closure:
        case_outcome_state = "resolved_pending_approval"
    else:
        case_outcome_state = "open"

    resolution_report: ResolutionReportDraftSchema | None = None
    if outcome is not None:
        resolution_report = ResolutionReportDraftSchema(
            originalConcernSummary=outcome.original_concern_summary or "",
            departmentsAndActionsSummary=outcome.departments_and_actions_summary or "",
            resolutionOutcome=outcome.resolution_outcome or "",
            nextSteps=outcome.next_steps or "",
            authorizedContact=outcome.authorized_contact or "",
            completionDate=(
                outcome.completion_date.isoformat() if outcome.completion_date else None
            ),
            isFinalApproved=bool(outcome.is_final_approved),
            studentNotificationConfirmed=bool(outcome.student_notification_confirmed),
            studentNotificationMethod=outcome.student_notification_method,
        )

    coord_approvals_needed = (
        pending_proposals_count
        + pending_verification_count
        + (1 if can_approve_closure else 0)
    )
    continuity_summary = ContinuitySummarySchema(
        pendingAcknowledgmentsCount=awaiting_ack_count,
        upcomingFollowUpsCount=upcoming_followups_count,
        overdueActionsCount=overdue_count,
        declinedReferralsCount=declined_count,
        alternativeProposalsCount=pending_proposals_count,
        coordinatorApprovalsRequiredCount=coord_approvals_needed,
    )

    dept_recipients = ", ".join(
        sorted({h.department.department_name for h in handoffs if h.department})
    )
    audit_actors = AuditActorsSchema(
        coordinator=(
            outcome.closed_by
            if outcome and outcome.closed_by
            else (
                support_plan.approved_by
                if support_plan and support_plan.approved_by
                else "Human approval required"
            )
        ),
        handoffAgent="Prepared" if handoffs else "Idle",
        continuityAgent=(
            f"Monitoring ({awaiting_ack_count} awaiting ack, {overdue_count} overdue)"
            if handoffs
            else "Idle"
        ),
        departmentalRecipient=dept_recipients or "Awaiting referral",
    )

    return FollowThroughWorkspaceResponse(
        caseId=case.id,
        metrics=metrics,
        handoffs=serialized_handoffs,
        timeline=timeline,
        continuitySummary=continuity_summary,
        emails=serialized_emails,
        resolutionReport=resolution_report,
        auditActors=audit_actors,
        caseOutcomeState=case_outcome_state,
        canApproveClosure=can_approve_closure,
        closureBlockingReasons=closure_blocking_reasons,
    )


async def get_follow_through_workspace(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    settings: Settings,
) -> FollowThroughWorkspaceResponse:
    ctx = await _load_follow_through_context(session, case_id)
    return _serialize_workspace(ctx, settings)


async def prepare_referrals_from_plan(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    payload: PrepareReferralsRequest,
) -> FollowThroughWorkspaceResponse:
    ctx = await _load_follow_through_context(session, case_id)
    case: Case = ctx["case"]
    support_plan: SupportPlan | None = ctx["support_plan"]
    sharing_plan: SharingPlan | None = ctx["sharing_plan"]
    consent: Consent | None = ctx["consent"]
    documents: list[CaseDocument] = ctx["documents"]
    existing_handoffs: list[DepartmentalHandoff] = ctx["handoffs"]

    if (
        support_plan is None
        or support_plan.plan_status != "approved_for_feature_04"
        or support_plan.approved_at is None
    ):
        raise AppError(
            code="invalid_case_state",
            message="Feature 03 support plan must be approved before preparing referrals.",
            status_code=status.HTTP_409_CONFLICT,
        )

    perm_ok, perm_reason, sharing_items = _authorized_sharing_items(
        case, sharing_plan, consent
    )
    if not perm_ok:
        raise AppError(
            code="invalid_case_state",
            message=perm_reason or "Feature 02 permissions are no longer valid.",
            status_code=status.HTTP_409_CONFLICT,
        )

    existing_by_task = {h.support_plan_task_id: h for h in existing_handoffs}
    dept_ids = {t.department_id for t in (support_plan.tasks or [])}
    depts_map = {
        d.id: d
        for d in (
            await session.execute(
                select(Department).where(Department.id.in_(dept_ids))
            )
        )
        .scalars()
        .all()
    }

    now = datetime.now(UTC)
    created_count = 0
    for task in support_plan.tasks or []:
        if task.id in existing_by_task:
            # Update recipient_email if newly supplied without duplicating handoff
            supplied_email = (payload.recipient_emails.get(str(task.department_id)) or "").strip()
            if supplied_email and not existing_by_task[task.id].recipient_email:
                existing_by_task[task.id].recipient_email = supplied_email
            continue

        item = sharing_items.get(task.department_id)
        if item is None:
            raise AppError(
                code="invalid_case_state",
                message=(
                    f"Task '{task.task_title}' targets a department without active "
                    "Feature 02 sharing authorization."
                ),
                status_code=status.HTTP_409_CONFLICT,
            )

        dept = depts_map.get(task.department_id)
        dept_name = dept.department_name if dept else "Department"
        dept_code = dept.department_code if dept else ""
        recipient_email = (
            payload.recipient_emails.get(str(task.department_id))
            or payload.recipient_emails.get(dept_code)
            or ""
        ).strip() or None

        handoff_id = uuid.uuid4()
        handoff = DepartmentalHandoff(
            id=handoff_id,
            case_id=case.id,
            support_plan_id=support_plan.id,
            support_plan_task_id=task.id,
            department_id=task.department_id,
            status="approved",
            recipient_email=recipient_email,
            acknowledgment_deadline=now + timedelta(hours=payload.acknowledgment_deadline_hours),
            next_action="Dispatch permission-filtered referral package",
            task_summary=task.task_description,
            delivery_confirmed=False,
            delivery_provider_status="Not dispatched",
        )
        session.add(handoff)
        await session.flush()

        attachments = _authorized_attachments_for_dept(documents, dept_code)
        body_preview = _build_filtered_referral_body(
            case_id=case.id,
            dept_name=dept_name,
            task_summary=task.task_description,
            item=item,
        )
        session.add(
            CommunicationRecord(
                id=uuid.uuid4(),
                case_id=case.id,
                handoff_id=handoff_id,
                category="referral",
                recipient_label=dept_name,
                recipient_address=recipient_email,
                subject=f"LOOPBACK Referral: {dept_name} (Case {str(case.id)[:8]})",
                body_preview=body_preview,
                authorized_attachments=attachments,
                provider_delivery_status="Preview only (not dispatched)",
                created_by=actor.actor_id,
            )
        )
        created_count += 1

    if ctx["outcome"] is None:
        effective = case.reviewed_data or case.extracted_data or {}
        actions_summary = "; ".join(
            f"{depts_map[t.department_id].department_name}: {t.task_description}"
            if t.department_id in depts_map
            else f"Department: {t.task_description}"
            for t in (support_plan.tasks or [])
        )
        session.add(
            CaseOutcome(
                id=uuid.uuid4(),
                case_id=case.id,
                outcome_state="open",
                original_concern_summary=str(effective.get("problem_summary") or ""),
                departments_and_actions_summary=actions_summary,
                resolution_outcome="",
                next_steps="",
                authorized_contact="",
                is_final_approved=False,
            )
        )

    session.add(
        CaseActivity(
            case_id=case.id,
            event_type="referrals_prepared",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={"created_count": created_count},
        )
    )

    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        logger.warning(
            "IntegrityError preparing referrals for case %s (%s)",
            case_id,
            type(exc.orig).__name__ if exc.orig else type(exc).__name__,
        )
        raise AppError(
            code="invalid_case_state",
            message="Referral preparation conflicted with existing database constraints.",
            status_code=status.HTTP_409_CONFLICT,
        ) from exc
    except SQLAlchemyError as exc:
        await session.rollback()
        logger.exception("Database error preparing referrals for case %s", case_id)
        raise AppError(
            code="database_unavailable",
            message="Failed to prepare departmental referrals.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def _load_handoff_or_404(
    ctx: dict[str, Any],
    handoff_id: uuid.UUID,
) -> DepartmentalHandoff:
    for h in ctx["handoffs"]:
        if h.id == handoff_id:
            return h
    raise AppError(
        code="handoff_not_found",
        message=f"Departmental handoff '{handoff_id}' was not found for this case.",
        status_code=status.HTTP_404_NOT_FOUND,
    )


def _enforce_department_actor_scope(
    actor: AuthenticatedActor,
    handoff: DepartmentalHandoff,
) -> None:
    if actor.role == "department_officer":
        dept_code = handoff.department.department_code if handoff.department else ""
        if not actor.department_code or actor.department_code != dept_code:
            raise AppError(
                code="department_access_denied",
                message="Department officers may only update handoffs for their own department.",
                status_code=status.HTTP_403_FORBIDDEN,
            )


async def send_referral(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    recipient_email: str | None = None,
) -> FollowThroughWorkspaceResponse:
    ctx = await _load_follow_through_context(session, case_id)
    handoff = await _load_handoff_or_404(ctx, handoff_id)
    perm_ok, perm_reason, sharing_items = _authorized_sharing_items(
        ctx["case"], ctx["sharing_plan"], ctx["consent"]
    )
    if not perm_ok or handoff.department_id not in sharing_items:
        raise AppError(
            code="invalid_case_state",
            message=perm_reason or "Consent or sharing authorization is no longer valid.",
            status_code=status.HTTP_409_CONFLICT,
        )

    target_email = (recipient_email or handoff.recipient_email or "").strip()
    if not target_email:
        raise AppError(
            code="invalid_input",
            message="A verified departmental recipient email address is required before sending.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    dept_name = handoff.department.department_name if handoff.department else "Department"
    body_text = _build_filtered_referral_body(
        case_id=case_id,
        dept_name=dept_name,
        task_summary=handoff.task_summary,
        item=sharing_items[handoff.department_id],
    )
    subject = f"LOOPBACK Referral: {dept_name} (Case {str(case_id)[:8]})"

    result = await dispatch_email_via_provider(
        settings=settings,
        to_address=target_email,
        subject=subject,
        body_text=body_text,
    )

    matching_comm = next(
        (c for c in ctx["emails"] if c.handoff_id == handoff.id and c.category == "referral"),
        None,
    )
    if not result.delivered:
        handoff.delivery_confirmed = False
        handoff.delivery_provider_status = result.provider_status
        if matching_comm is not None:
            matching_comm.recipient_address = target_email
            matching_comm.provider_name = result.provider_name
            matching_comm.provider_delivery_status = result.provider_status
            matching_comm.error_detail = result.error_detail
        session.add(
            CaseActivity(
                case_id=case_id,
                event_type="referral_send_failed",
                actor_type=actor.actor_type,
                actor_id=actor.actor_id,
                event_metadata={
                    "handoff_id": str(handoff.id),
                    "provider": result.provider_name,
                },
            )
        )
        await session.commit()
        raise AppError(
            code="email_provider_unavailable",
            message=result.error_detail or "Email provider failed to deliver referral.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    now = datetime.now(UTC)
    handoff.recipient_email = target_email
    handoff.status = "sent"
    handoff.delivery_confirmed = True
    handoff.delivery_provider_status = result.provider_status
    handoff.sent_at = now
    if handoff.acknowledgment_deadline is None:
        handoff.acknowledgment_deadline = now + timedelta(hours=48)
    handoff.next_action = "Await departmental acknowledgment and owner assignment"
    if matching_comm is not None:
        matching_comm.recipient_address = target_email
        matching_comm.provider_name = result.provider_name
        matching_comm.provider_delivery_status = result.provider_status
        matching_comm.provider_message_id = result.message_id
        matching_comm.dispatched_at = now
        matching_comm.error_detail = None

    session.add(
        CaseActivity(
            case_id=case_id,
            event_type="referral_sent",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={
                "handoff_id": str(handoff.id),
                "provider": result.provider_name,
            },
        )
    )
    await session.commit()
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def record_manual_delivery(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    payload: ManualDeliveryRequest,
) -> FollowThroughWorkspaceResponse:
    """Explicitly record an alternative/manual referral delivery when email is unavailable."""
    ctx = await _load_follow_through_context(session, case_id)
    handoff = await _load_handoff_or_404(ctx, handoff_id)
    perm_ok, perm_reason, sharing_items = _authorized_sharing_items(
        ctx["case"], ctx["sharing_plan"], ctx["consent"]
    )
    if not perm_ok or handoff.department_id not in sharing_items:
        raise AppError(
            code="invalid_case_state",
            message=perm_reason or "Consent or sharing authorization is no longer valid.",
            status_code=status.HTTP_409_CONFLICT,
        )
    if handoff.status not in {"approved", "draft"}:
        raise AppError(
            code="invalid_case_state",
            message=f"Manual delivery cannot be recorded when handoff is '{handoff.status}'.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(UTC)
    method = payload.delivery_method.strip()
    handoff.delivery_confirmed = True
    handoff.delivery_provider_status = f"Manual delivery ({method})"
    handoff.manual_delivery_method = method
    handoff.manual_delivery_recorded_by = actor.actor_id
    handoff.manual_delivery_at = now
    handoff.status = "awaiting_acceptance"
    handoff.sent_at = now
    if handoff.acknowledgment_deadline is None:
        handoff.acknowledgment_deadline = now + timedelta(hours=48)
    handoff.next_action = "Await departmental acknowledgment and owner assignment"

    session.add(
        CaseActivity(
            case_id=case_id,
            event_type="referral_manual_delivery_recorded",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={"handoff_id": str(handoff.id), "method": method},
        )
    )
    await session.commit()
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def record_handoff_acknowledgment(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    payload: HandoffAcknowledgeRequest,
) -> FollowThroughWorkspaceResponse:
    ctx = await _load_follow_through_context(session, case_id)
    handoff = await _load_handoff_or_404(ctx, handoff_id)
    _enforce_department_actor_scope(actor, handoff)

    if not handoff.delivery_confirmed:
        raise AppError(
            code="invalid_case_state",
            message=(
                "Referral cannot be accepted or declined before confirmed delivery "
                "(email dispatch or recorded manual delivery)."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    if handoff.status not in {"sent", "awaiting_acceptance", "overdue"}:
        raise AppError(
            code="invalid_case_state",
            message=(
                f"Handoff in status '{handoff.status}' cannot be acknowledged or declined."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(UTC)
    if payload.decision == "accepted":
        owner = (payload.assigned_owner or handoff.assigned_owner or "").strip()
        if not owner:
            raise AppError(
                code="invalid_input",
                message="An assigned human owner is required when accepting a handoff.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        handoff.status = "accepted"
        handoff.assigned_owner = owner
        handoff.accepted_at = now
        handoff.declined_reason = None
        handoff.next_action = (
            (payload.next_action or "").strip()
            or "Begin departmental task execution"
        )
        event_type = "handoff_accepted"
    else:
        reason = (payload.reason or "").strip()
        if not reason:
            raise AppError(
                code="invalid_input",
                message="A decline reason is required when declining a referral.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        handoff.status = "declined"
        handoff.declined_reason = reason
        handoff.next_action = "Coordinator review and alternative routing required"
        event_type = "handoff_declined"

    handoff.updated_at = now
    session.add(
        CaseActivity(
            case_id=case_id,
            event_type=event_type,
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={"handoff_id": str(handoff.id), "decision": payload.decision},
        )
    )
    await session.commit()
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def update_handoff_progress(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    payload: HandoffProgressUpdateRequest,
) -> FollowThroughWorkspaceResponse:
    ctx = await _load_follow_through_context(session, case_id)
    handoff = await _load_handoff_or_404(ctx, handoff_id)
    _enforce_department_actor_scope(actor, handoff)

    allowed_from: dict[str, set[str]] = {
        "in_progress": {"accepted", "in_progress", "overdue"},
        "completed_pending_verification": {"accepted", "in_progress", "overdue"},
        "escalated": {"sent", "awaiting_acceptance", "accepted", "in_progress", "overdue"},
        "overdue": {"sent", "awaiting_acceptance", "accepted", "in_progress"},
    }
    if handoff.status not in allowed_from.get(payload.status, set()):
        raise AppError(
            code="invalid_case_state",
            message=(
                f"Invalid transition from '{handoff.status}' to '{payload.status}'."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    if payload.status == "completed_pending_verification":
        notes = (payload.outcome_notes or handoff.outcome_notes or "").strip()
        if len(notes) < 5:
            raise AppError(
                code="invalid_input",
                message=(
                    "Substantive completion notes (at least 5 characters) are required "
                    "to submit a task for coordinator verification."
                ),
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        handoff.outcome_notes = notes
        handoff.completed_at = datetime.now(UTC)
        handoff.next_action = "Awaiting coordinator outcome verification"

    if payload.status == "escalated":
        esc_reason = (payload.escalation_reason or "").strip()
        if not esc_reason:
            raise AppError(
                code="invalid_input",
                message="An escalation reason is required when escalating a handoff.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        handoff.escalation_reason = esc_reason

    if payload.assigned_owner is not None:
        handoff.assigned_owner = payload.assigned_owner.strip() or handoff.assigned_owner
    if payload.next_action is not None:
        handoff.next_action = payload.next_action.strip() or handoff.next_action
    if payload.outcome_evidence:
        handoff.outcome_evidence = payload.outcome_evidence
    if payload.acknowledgment_deadline is not None:
        handoff.acknowledgment_deadline = payload.acknowledgment_deadline

    handoff.status = payload.status
    handoff.updated_at = datetime.now(UTC)

    session.add(
        CaseActivity(
            case_id=case_id,
            event_type=f"handoff_{payload.status}",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={"handoff_id": str(handoff.id), "status": payload.status},
        )
    )
    await session.commit()
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def verify_handoff_outcome(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    payload: HandoffVerifyOutcomeRequest,
) -> FollowThroughWorkspaceResponse:
    """Coordinator-only verification or rejection of a department's reported completion."""
    ctx = await _load_follow_through_context(session, case_id)
    handoff = await _load_handoff_or_404(ctx, handoff_id)

    if handoff.status not in {"completed_pending_verification", "completed"}:
        raise AppError(
            code="invalid_case_state",
            message=(
                f"Handoff in status '{handoff.status}' is not awaiting coordinator verification."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(UTC)
    note = payload.verification_note.strip()
    handoff.verification_note = note
    handoff.verified_by = actor.actor_id
    handoff.verified_at = now
    if payload.decision == "verified":
        handoff.status = "verified"
        handoff.next_action = "Outcome verified by coordinator"
        event_type = "handoff_outcome_verified"
    else:
        handoff.status = "in_progress"
        handoff.next_action = f"Further work requested by coordinator: {note}"
        event_type = "handoff_outcome_rejected"

    handoff.updated_at = now
    session.add(
        CaseActivity(
            case_id=case_id,
            event_type=event_type,
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={"handoff_id": str(handoff.id), "decision": payload.decision},
        )
    )
    await session.commit()
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def record_student_notification(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    payload: StudentNotificationRecordRequest,
) -> FollowThroughWorkspaceResponse:
    """Explicitly record an alternative/manual student notification when email is unconfigured."""
    ctx = await _load_follow_through_context(session, case_id)
    case: Case = ctx["case"]
    outcome: CaseOutcome | None = ctx["outcome"]
    effective = case.reviewed_data or case.extracted_data or {}

    if outcome is None:
        outcome = CaseOutcome(
            id=uuid.uuid4(),
            case_id=case_id,
            outcome_state="open",
            original_concern_summary=str(effective.get("problem_summary") or ""),
            departments_and_actions_summary="; ".join(
                f"{(h.department.department_name if h.department else 'Dept')}: {h.task_summary}"
                for h in ctx["handoffs"]
            ),
            resolution_outcome="",
            next_steps="",
            authorized_contact="",
            is_final_approved=False,
        )
        session.add(outcome)

    now = datetime.now(UTC)
    method = payload.method.strip()
    outcome.student_notification_confirmed = True
    outcome.student_notification_method = method
    outcome.student_notification_recorded_by = actor.actor_id
    outcome.student_notification_at = now
    outcome.updated_at = now

    session.add(
        CaseActivity(
            case_id=case_id,
            event_type="student_notification_recorded",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={"method": method},
        )
    )
    await session.commit()
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def prepare_handoff_followup(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
) -> FollowThroughWorkspaceResponse:
    ctx = await _load_follow_through_context(session, case_id)
    handoff = await _load_handoff_or_404(ctx, handoff_id)
    dept_name = handoff.department.department_name if handoff.department else "Department"

    session.add(
        CommunicationRecord(
            id=uuid.uuid4(),
            case_id=case_id,
            handoff_id=handoff.id,
            category="progress",
            recipient_label=dept_name,
            recipient_address=handoff.recipient_email,
            subject=f"Follow-up Reminder: {dept_name} Acknowledgment (Case {str(case_id)[:8]})",
            body_preview=(
                f"Continuity Agent prepared reminder for {dept_name}: "
                f"please confirm acknowledgment and assigned owner for '{handoff.task_summary}'."
            ),
            authorized_attachments=[],
            provider_delivery_status="Prepared for coordinator review (not dispatched)",
            created_by=actor.actor_id,
        )
    )
    session.add(
        CaseActivity(
            case_id=case_id,
            event_type="followup_reminder_prepared",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={"handoff_id": str(handoff.id)},
        )
    )
    await session.commit()
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def propose_alternative_routing(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    payload: AlternativeProposalCreateRequest,
) -> FollowThroughWorkspaceResponse:
    ctx = await _load_follow_through_context(session, case_id)
    handoff = await _load_handoff_or_404(ctx, handoff_id)

    target_dept = (
        await session.execute(
            select(Department).where(
                Department.id == payload.target_department_id,
                Department.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if target_dept is None:
        raise AppError(
            code="department_not_found",
            message="Target alternative department was not found or is inactive.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    session.add(
        AlternativeRoutingProposal(
            id=uuid.uuid4(),
            handoff_id=handoff.id,
            case_id=case_id,
            target_department_id=target_dept.id,
            rationale=payload.rationale.strip(),
            status="pending_review",
            proposed_by=actor.actor_id,
        )
    )
    session.add(
        CaseActivity(
            case_id=case_id,
            event_type="alternative_routing_proposed",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={
                "handoff_id": str(handoff.id),
                "target_department_id": str(target_dept.id),
            },
        )
    )
    await session.commit()
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def review_alternative_routing(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    handoff_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    payload: AlternativeProposalReviewRequest,
) -> FollowThroughWorkspaceResponse:
    ctx = await _load_follow_through_context(session, case_id)
    handoff = await _load_handoff_or_404(ctx, handoff_id)

    proposal = next(
        (p for p in (handoff.proposals or []) if p.id == payload.proposalId),
        None,
    )
    if proposal is None:
        raise AppError(
            code="proposal_not_found",
            message=f"Alternative proposal '{payload.proposalId}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if proposal.status != "pending_review":
        raise AppError(
            code="invalid_case_state",
            message=f"Proposal has already been reviewed ({proposal.status}).",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(UTC)
    proposal.status = payload.decision
    proposal.reviewed_by = actor.actor_id
    proposal.reviewed_at = now

    if payload.decision == "approved":
        perm_ok, perm_reason, sharing_items = _authorized_sharing_items(
            ctx["case"], ctx["sharing_plan"], ctx["consent"]
        )
        if not perm_ok or proposal.target_department_id not in sharing_items:
            raise AppError(
                code="invalid_case_state",
                message=(
                    perm_reason
                    or "Target alternative department lacks Feature 02 sharing authorization."
                ),
                status_code=status.HTTP_409_CONFLICT,
            )

    session.add(
        CaseActivity(
            case_id=case_id,
            event_type=f"alternative_routing_{payload.decision}",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={"proposal_id": str(proposal.id)},
        )
    )
    await session.commit()
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def send_communication_email(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    email_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
) -> EmailDispatchRecordSchema:
    ctx = await _load_follow_through_context(session, case_id)
    rec = next((c for c in ctx["emails"] if c.id == email_id), None)
    if rec is None:
        raise AppError(
            code="email_not_found",
            message=f"Communication record '{email_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    perm_ok, perm_reason, _items = _authorized_sharing_items(
        ctx["case"], ctx["sharing_plan"], ctx["consent"]
    )
    if not perm_ok:
        raise AppError(
            code="invalid_case_state",
            message=perm_reason or "Consent or sharing permissions are no longer valid.",
            status_code=status.HTTP_409_CONFLICT,
        )

    result = await dispatch_email_via_provider(
        settings=settings,
        to_address=rec.recipient_address or "",
        subject=rec.subject,
        body_text=rec.body_preview,
    )
    if not result.delivered:
        rec.provider_name = result.provider_name
        rec.provider_delivery_status = result.provider_status
        rec.error_detail = result.error_detail
        session.add(
            CaseActivity(
                case_id=case_id,
                event_type="email_send_failed",
                actor_type=actor.actor_type,
                actor_id=actor.actor_id,
                event_metadata={"email_id": str(rec.id), "provider": result.provider_name},
            )
        )
        await session.commit()
        raise AppError(
            code="email_provider_unavailable",
            message=result.error_detail or "Email provider failed to send message.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    now = datetime.now(UTC)
    rec.provider_name = result.provider_name
    rec.provider_delivery_status = result.provider_status
    rec.provider_message_id = result.message_id
    rec.dispatched_at = now
    rec.error_detail = None
    session.add(
        CaseActivity(
            case_id=case_id,
            event_type="email_sent",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={"email_id": str(rec.id), "provider": result.provider_name},
        )
    )
    await session.commit()
    return _serialize_email_record(
        rec,
        provider_configured=True,
        provider_reason=None,
        permission_ok=True,
        permission_reason=None,
    )


async def update_resolution_report_draft(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    payload: ResolutionReportUpdateRequest,
) -> FollowThroughWorkspaceResponse:
    ctx = await _load_follow_through_context(session, case_id)
    case: Case = ctx["case"]
    outcome: CaseOutcome | None = ctx["outcome"]
    effective = case.reviewed_data or case.extracted_data or {}

    if outcome is None:
        outcome = CaseOutcome(
            id=uuid.uuid4(),
            case_id=case_id,
            outcome_state="open",
            original_concern_summary=str(effective.get("problem_summary") or ""),
            departments_and_actions_summary="; ".join(
                f"{(h.department.department_name if h.department else 'Dept')}: {h.task_summary}"
                for h in ctx["handoffs"]
            ),
        )
        session.add(outcome)

    if outcome.outcome_state == "closed" and outcome.is_final_approved:
        raise AppError(
            code="invalid_case_state",
            message="Closed case outcome records cannot be edited.",
            status_code=status.HTTP_409_CONFLICT,
        )

    if payload.originalConcernSummary is not None:
        outcome.original_concern_summary = payload.originalConcernSummary
    if payload.departmentsAndActionsSummary is not None:
        outcome.departments_and_actions_summary = payload.departmentsAndActionsSummary
    if payload.resolutionOutcome is not None:
        outcome.resolution_outcome = payload.resolutionOutcome
    if payload.nextSteps is not None:
        outcome.next_steps = payload.nextSteps
    if payload.authorizedContact is not None:
        outcome.authorized_contact = payload.authorizedContact
    outcome.updated_at = datetime.now(UTC)

    session.add(
        CaseActivity(
            case_id=case_id,
            event_type="resolution_report_updated",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={},
        )
    )
    await session.commit()
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def approve_case_closure(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    outcome_notes: str,
) -> FollowThroughWorkspaceResponse:
    ctx = await _load_follow_through_context(session, case_id)
    workspace = _serialize_workspace(ctx, settings)
    if not workspace.canApproveClosure:
        raise AppError(
            code="invalid_case_state",
            message=(
                "Cannot close case until all closure prerequisites are satisfied: "
                + "; ".join(workspace.closureBlockingReasons)
            ),
            status_code=status.HTTP_409_CONFLICT,
            details={"blocking_reasons": workspace.closureBlockingReasons},
        )

    outcome: CaseOutcome | None = ctx["outcome"]
    case: Case = ctx["case"]
    now = datetime.now(UTC)
    if outcome is None:
        effective = case.reviewed_data or case.extracted_data or {}
        outcome = CaseOutcome(
            id=uuid.uuid4(),
            case_id=case_id,
            outcome_state="closed",
            original_concern_summary=str(effective.get("problem_summary") or ""),
            departments_and_actions_summary="; ".join(
                f"{(h.department.department_name if h.department else 'Dept')}: {h.task_summary}"
                for h in ctx["handoffs"]
            ),
            resolution_outcome=outcome_notes.strip(),
            completion_date=now,
            is_final_approved=True,
            closed_at=now,
            closed_by=actor.actor_id,
            closure_notes=outcome_notes.strip(),
        )
        session.add(outcome)
    else:
        outcome.outcome_state = "closed"
        outcome.resolution_outcome = outcome.resolution_outcome or outcome_notes.strip()
        outcome.completion_date = outcome.completion_date or now
        outcome.is_final_approved = True
        outcome.closed_at = now
        outcome.closed_by = actor.actor_id
        outcome.closure_notes = outcome_notes.strip()
        outcome.updated_at = now

    session.add(
        CaseActivity(
            case_id=case_id,
            event_type="case_closed",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={"closed_by": actor.actor_id},
        )
    )
    await session.commit()
    return await get_follow_through_workspace(
        session=session, case_id=case_id, settings=settings
    )
