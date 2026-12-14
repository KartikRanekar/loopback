"""Student journey: choose departments -> approve sharing -> approve roadmap -> outcome.

Every write locks the case row, re-reads current state and commits once. LLM calls happen
outside any transaction, and their result is discarded if another request got there first.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthenticatedActor
from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import Case, CaseActivity
from app.db.models_consent import CaseDocument, Department, InstitutionalPolicy, SharingPlan
from app.db.models_journey import (
    JourneyAction,
    JourneyActionUpdate,
    JourneyEmailDelivery,
    JourneyOutcome,
    JourneyRoadmap,
    JourneySharingDepartment,
    JourneySharingPlan,
)
from app.db.models_routing import SupportPlan
from app.schemas.journey import (
    ActionUpdateRequest,
    DepartmentAction,
    DepartmentViewResponse,
    EmailDeliveryView,
    JourneyResponse,
    OutcomeDepartment,
    OutcomeView,
    RoadmapAction,
    RoadmapView,
    SharedItem,
    SharingDepartment,
    SharingPlanView,
    StudentContactRequest,
    StudentContactResponse,
    VerifiedResult,
)
from app.services.consent_policy_engine import CATEGORY_KEYWORDS
from app.services.email_provider import (
    check_email_provider_configuration,
    dispatch_email_via_provider,
    missing_email_settings,
)
from app.services.journey_engine import (
    ApprovedDepartment,
    CaseFact,
    DepartmentInfo,
    JourneyEngine,
    roadmap_steps,
)
from app.services.journey_schedule import (
    build_schedule,
    next_working_day,
    order_steps,
    total_working_days,
)

READY_STATUS = "approved_for_feature_02"
# An interrupted send older than this may be retried by the student.
SENDING_TIMEOUT = timedelta(minutes=2)


# --- Small helpers ---------------------------------------------------------------------


def _conflict(code: str, message: str) -> AppError:
    return AppError(code=code, message=message, status_code=status.HTTP_409_CONFLICT)


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _opt_utc(value: datetime | None) -> datetime | None:
    return _utc(value) if value else None


def _digest(value: Any) -> str:
    canonical = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def mask_email(email: str | None) -> str | None:
    if not email:
        return None
    local, _, domain = email.partition("@")
    return f"{local[0]}{'•' * max(2, min(len(local) - 1, 6))}@{domain}"


_ICONS = (
    ("transport", "directions_bus"),
    ("financ", "savings"),
    ("account", "receipt_long"),
    ("academic", "school"),
    ("regist", "assignment_ind"),
    ("counsel", "diversity_3"),
    ("health", "health_and_safety"),
    ("hous", "home"),
    ("librar", "local_library"),
)


def _icon(department: Department) -> str:
    name = f"{department.department_code} {department.department_name}".lower()
    return next((icon for key, icon in _ICONS if key in name), "handshake")


def _case_data(case: Case) -> dict[str, Any]:
    return case.reviewed_data or case.extracted_data or {}


def _summary(case: Case) -> str:
    return str(_case_data(case).get("problem_summary") or "").strip()


def build_case_facts(case: Case, documents: list[CaseDocument]) -> list[CaseFact]:
    """Split the reviewed case into small pieces, so a department can be sent just one."""
    data = _case_data(case)
    facts: list[CaseFact] = []
    seen: set[str] = set()

    def add(prefix: str, label: str, raw: Any) -> None:
        text = str(raw or "").strip()
        if text and text.lower() not in seen:
            seen.add(text.lower())
            facts.append(CaseFact(id=f"{prefix}{len(facts) + 1}", label=label, text=text))

    for item in data.get("confirmed_facts") or []:
        add("F", "Your situation", item.get("fact"))
    for item in data.get("support_requirements") or []:
        add("R", "Help you asked for", item.get("requirement"))
    for item in data.get("relevant_deadlines") or []:
        add("D", "Important date", item.get("original_deadline_wording"))
    for document in documents:
        add("E", "Supporting document", document.title)
    if not facts:
        add("S", "Your situation", data.get("problem_summary"))
    return facts


def _allowed_facts(
    facts: list[CaseFact], department: Department, policies: list[InstitutionalPolicy]
) -> list[CaseFact]:
    """Remove facts that an active institutional rule forbids this department to receive."""
    denied = {
        policy.information_category
        for policy in policies
        if policy.effect == "deny"
        and (policy.department_code or department.department_code).lower()
        == department.department_code.lower()
    }

    def categories(fact: CaseFact) -> set[str]:
        text = fact.text.lower()
        matched = {c for c, words in CATEGORY_KEYWORDS.items() if any(w in text for w in words)}
        group = "support_requirements" if fact.id[0] in "RS" else "relevant_evidence"
        return matched | {group}

    return [fact for fact in facts if not categories(fact) & denied]


def _info(department: Department) -> DepartmentInfo:
    return DepartmentInfo(
        code=department.department_code,
        name=department.department_name,
        description=department.description,
    )


def _log(
    case_id: uuid.UUID, event: str, actor: AuthenticatedActor, **metadata: Any
) -> CaseActivity:
    return CaseActivity(
        case_id=case_id,
        event_type=event,
        actor_type=actor.actor_type,
        actor_id=actor.actor_id,
        event_metadata={"role": actor.role, "auth_mode": actor.auth_mode, **metadata},
    )


# --- Loading and access ----------------------------------------------------------------


@asynccontextmanager
async def _database(session: AsyncSession) -> AsyncIterator[None]:
    """Roll back on any failure and hide driver details from the client."""
    try:
        yield
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="We could not save or load this case. Nothing was changed. Please try again.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    except BaseException:
        await session.rollback()
        raise


def authorize_case(case: Case, actor: AuthenticatedActor) -> None:
    """Students open only their own case. Staff roles are limited by each endpoint."""
    if actor.role in {"coordinator", "administrator"}:
        return
    if actor.role == "student":
        if case.student_actor_id is not None and case.student_actor_id == actor.actor_id:
            return
        # Local development only: an unassigned case can be opened by the demo student.
        if case.student_actor_id is None and actor.auth_mode == "development_opt_in":
            return
    raise AppError(
        code="case_access_denied",
        message="This case is not linked to your account.",
        status_code=status.HTTP_403_FORBIDDEN,
    )


async def _load_case(session: AsyncSession, case_id: uuid.UUID, *, lock: bool = False) -> Case:
    statement = select(Case).where(Case.id == case_id).execution_options(populate_existing=True)
    if lock:
        statement = statement.with_for_update()
    case = (await session.execute(statement)).scalar_one_or_none()
    if case is None:
        raise AppError(
            code="case_not_found",
            message="We could not find this case.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return case


async def _active_sharing(session: AsyncSession, case_id: uuid.UUID) -> JourneySharingPlan | None:
    statement = (
        select(JourneySharingPlan)
        .where(JourneySharingPlan.case_id == case_id, JourneySharingPlan.status != "superseded")
        .execution_options(populate_existing=True)
    )
    return (await session.execute(statement)).scalar_one_or_none()


async def _active_roadmap(session: AsyncSession, case_id: uuid.UUID) -> JourneyRoadmap | None:
    statement = (
        select(JourneyRoadmap)
        .where(JourneyRoadmap.case_id == case_id, JourneyRoadmap.status != "superseded")
        .execution_options(populate_existing=True)
    )
    return (await session.execute(statement)).scalar_one_or_none()


async def _next_version(session: AsyncSession, model: Any, case_id: uuid.UUID) -> int:
    statement = select(func.max(model.version)).where(model.case_id == case_id)
    return ((await session.execute(statement)).scalar() or 0) + 1


@dataclass
class _Context:
    case: Case
    sharing: JourneySharingPlan | None
    roadmap: JourneyRoadmap | None


async def _open(
    session: AsyncSession, case_id: uuid.UUID, actor: AuthenticatedActor, *, lock: bool = False
) -> _Context:
    case = await _load_case(session, case_id, lock=lock)
    authorize_case(case, actor)
    if case.status != READY_STATUS:
        raise _conflict(
            "case_not_ready",
            "Your case is still being reviewed. You can choose support once that is finished.",
        )
    return _Context(
        case=case,
        sharing=await _active_sharing(session, case_id),
        roadmap=await _active_roadmap(session, case_id),
    )


async def _approved_documents(session: AsyncSession, case_id: uuid.UUID) -> list[CaseDocument]:
    statement = (
        select(CaseDocument)
        .where(CaseDocument.case_id == case_id, CaseDocument.verification_state == "approved")
        .order_by(CaseDocument.created_at, CaseDocument.id)
    )
    return list((await session.execute(statement)).scalars().all())


async def _active_policies(session: AsyncSession) -> list[InstitutionalPolicy]:
    statement = select(InstitutionalPolicy).where(InstitutionalPolicy.is_active.is_(True))
    return list((await session.execute(statement)).scalars().all())


# --- Reading the journey ---------------------------------------------------------------


def _items_view(items: list[dict[str, Any]]) -> list[SharedItem]:
    return [
        SharedItem(label=i["label"], text=i["text"], whyRelevant=i["whyRelevant"]) for i in items
    ]


def _sharing_department_view(row: JourneySharingDepartment) -> SharingDepartment:
    return SharingDepartment(
        departmentId=row.department_id,
        name=row.department.department_name,
        icon=_icon(row.department),
        whyRelevant=row.why_relevant,
        problemAddressed=row.problem_addressed,
        assistance=row.assistance,
        explanation=row.explanation,
        selected=row.is_selected,
        expectedHelp=row.expected_help,
        items=_items_view(row.proposed_items),
        proposalHash=row.proposal_hash,
        decision=row.decision,  # type: ignore[arg-type]
        decidedAt=_opt_utc(row.decided_at),
    )


def _timeline_status(action: JourneyAction, now: datetime) -> str:
    """A passed date only ever means "waiting to hear", never "done"."""
    if action.status == "planned" and action.planned_start and _utc(action.planned_start) <= now:
        return "awaiting_update"
    return action.status


def _roadmap_view(
    roadmap: JourneyRoadmap, sharing: JourneySharingPlan, settings: Settings
) -> RoadmapView:
    now = datetime.now(UTC)
    actions = sorted(roadmap.actions, key=lambda a: a.sequence)
    ends = [_utc(a.planned_end) for a in actions if a.planned_end]
    outcome_day = None
    if roadmap.status == "approved" and ends:
        local_end = max(ends).astimezone(ZoneInfo(settings.app_timezone))
        outcome_day = datetime.combine(
            next_working_day(local_end.date()), local_end.timetz()
        ).astimezone(UTC)
    return RoadmapView(
        roadmapId=roadmap.id,
        version=roadmap.version,
        sharingPlanVersion=sharing.version,
        status=roadmap.status,  # type: ignore[arg-type]
        planHash=roadmap.plan_hash,
        problemStatement=roadmap.problem_statement,
        expectedOutcome=roadmap.expected_outcome,
        totalWorkingDays=total_working_days(roadmap_steps(actions)),
        approvedAt=_opt_utc(roadmap.approved_at),
        actions=[
            RoadmapAction(
                actionId=a.id,
                key=a.action_key,
                departmentId=a.department_id,
                departmentName=a.department.department_name,
                icon=_icon(a.department),
                title=a.title,
                description=a.description,
                whyNeeded=a.why_needed,
                howItHelps=a.how_it_helps,
                expectedOutcome=a.expected_outcome,
                deliverable=a.deliverable,
                estimatedDays=a.estimated_days,
                dependsOn=list(a.depends_on),
                status=_timeline_status(a, now),  # type: ignore[arg-type]
                plannedStart=_opt_utc(a.planned_start),
                plannedEnd=_opt_utc(a.planned_end),
                actualStartedAt=_opt_utc(a.actual_started_at),
                actualCompletedAt=_opt_utc(a.actual_completed_at),
                verifiedResult=a.result_summary if a.status == "completed" else None,
            )
            for a in actions
        ],
        completedCount=sum(a.status == "completed" for a in actions),
        inProgressCount=sum(a.status == "in_progress" for a in actions),
        outcomePlannedFor=outcome_day,
    )


def _outcome_state(roadmap: JourneyRoadmap) -> str:
    """Changes only when the approved plan or recorded progress changes."""
    return _digest(
        [
            roadmap.plan_hash,
            [
                [a.action_key, a.status, a.result_summary]
                for a in sorted(roadmap.actions, key=lambda a: a.sequence)
            ],
        ]
    )


async def _current_outcome(
    session: AsyncSession, roadmap: JourneyRoadmap | None
) -> JourneyOutcome | None:
    if roadmap is None or roadmap.status != "approved":
        return None
    statement = select(JourneyOutcome).where(
        JourneyOutcome.roadmap_id == roadmap.id,
        JourneyOutcome.state_hash == _outcome_state(roadmap),
    )
    return (await session.execute(statement)).scalar_one_or_none()


async def _delivery(
    session: AsyncSession, outcome: JourneyOutcome | None, recipient: str | None
) -> JourneyEmailDelivery | None:
    if outcome is None or not recipient:
        return None
    statement = (
        select(JourneyEmailDelivery)
        .where(
            JourneyEmailDelivery.outcome_id == outcome.id,
            JourneyEmailDelivery.recipient == recipient,
        )
        .execution_options(populate_existing=True)
    )
    return (await session.execute(statement)).scalar_one_or_none()


def _delivery_status(delivery: JourneyEmailDelivery) -> str:
    stale = datetime.now(UTC) - _utc(delivery.last_attempt_at) > SENDING_TIMEOUT
    return "failed" if delivery.status == "sending" and stale else delivery.status


async def get_journey(
    session: AsyncSession, case_id: uuid.UUID, actor: AuthenticatedActor, settings: Settings
) -> JourneyResponse:
    async with _database(session):
        case = await _load_case(session, case_id)
        authorize_case(case, actor)
        sharing = await _active_sharing(session, case_id)
        roadmap = await _active_roadmap(session, case_id)
        outcome = await _current_outcome(session, roadmap)
        delivery = await _delivery(session, outcome, case.student_email)
        earlier = False
        for model in (SharingPlan, SupportPlan):
            found = await session.execute(
                select(model.id).where(model.case_id == case_id).limit(1)
            )
            earlier = earlier or found.first() is not None

    sharing_view = None
    if sharing:
        sharing_view = SharingPlanView(
            planId=sharing.id,
            version=sharing.version,
            status=sharing.status,  # type: ignore[arg-type]
            approvedAt=_opt_utc(sharing.approved_at),
            departments=[_sharing_department_view(d) for d in sharing.departments],
        )
    outcome_view = None
    if outcome:
        outcome_view = OutcomeView(
            outcomeId=outcome.id, createdAt=_utc(outcome.created_at), **outcome.content
        )
    email_view = None
    if delivery:
        email_view = EmailDeliveryView(
            status=_delivery_status(delivery),  # type: ignore[arg-type]
            sentAt=_opt_utc(delivery.sent_at),
            lastAttemptAt=_utc(delivery.last_attempt_at),
        )
    return JourneyResponse(
        caseId=case.id,
        caseReady=case.status == READY_STATUS,
        problemSummary=_summary(case),
        timezone=settings.app_timezone,
        hasEarlierRecords=earlier,
        maskedEmail=mask_email(case.student_email),
        sharing=sharing_view,
        roadmap=_roadmap_view(roadmap, sharing, settings) if roadmap and sharing else None,
        outcome=outcome_view,
        email=email_view,
    )


# --- Feature 02: choose departments and approve sharing --------------------------------


async def recommend_departments(
    session: AsyncSession, case_id: uuid.UUID, actor: AuthenticatedActor, engine: JourneyEngine
) -> None:
    """Analyse the case once. Later calls keep the existing recommendations."""
    async with _database(session):
        ctx = await _open(session, case_id, actor)
        if ctx.sharing:
            return
        statement = (
            select(Department)
            .where(Department.is_active.is_(True))
            .order_by(Department.department_name)
        )
        departments = list((await session.execute(statement)).scalars().all())
        if not departments:
            raise _conflict(
                "no_departments", "No support departments have been set up yet. Please ask staff."
            )
        facts = build_case_facts(ctx.case, await _approved_documents(session, case_id))
        summary = _summary(ctx.case)
        await session.commit()

    result = await engine.recommend(
        summary=summary, facts=facts, departments=[_info(d) for d in departments]
    )
    if not result.recommendations:
        raise AppError(
            code="no_matching_departments",
            message=(
                "We could not match this case to a support department. "
                "Please try again or speak to your coordinator."
            ),
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    async with _database(session):
        ctx = await _open(session, case_id, actor, lock=True)
        if ctx.sharing:  # Another tab finished first.
            return
        by_code = {d.department_code: d for d in departments}
        plan = JourneySharingPlan(
            id=uuid.uuid4(),
            case_id=case_id,
            version=await _next_version(session, JourneySharingPlan, case_id),
            status="recommended",
            model_name=engine.model_name,
            prompt_version=engine.prompt_version,
            created_by=actor.actor_id,
        )
        session.add(plan)
        await session.flush()
        for position, item in enumerate(result.recommendations):
            session.add(
                JourneySharingDepartment(
                    plan_id=plan.id,
                    department_id=by_code[item.department_code].id,
                    position=position,
                    why_relevant=item.why_relevant,
                    problem_addressed=item.problem_addressed,
                    assistance=item.assistance,
                    explanation=item.explanation,
                )
            )
        session.add(
            _log(
                case_id,
                "journey_departments_recommended",
                actor,
                version=plan.version,
                departments=[r.department_code for r in result.recommendations],
            )
        )
        await session.commit()


def _editable(ctx: _Context) -> JourneySharingPlan:
    if ctx.sharing is None:
        raise _conflict("no_sharing_plan", "Please wait for your recommendations to load first.")
    if ctx.sharing.status == "approved":
        raise _conflict(
            "sharing_already_approved",
            "You have already approved this sharing plan. Choose 'Change my choices' to edit it.",
        )
    return ctx.sharing


def _proposal_hash(row: JourneySharingDepartment) -> str:
    return _digest([str(row.department_id), row.expected_help, row.proposed_items])


async def preview_sharing(
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    engine: JourneyEngine,
    department_ids: list[uuid.UUID],
) -> None:
    """Record the selection and prepare a proposal for each newly selected department."""
    wanted = set(department_ids)
    async with _database(session):
        ctx = await _open(session, case_id, actor)
        plan = _editable(ctx)
        plan_id = plan.id
        rows = {row.department_id: row for row in plan.departments}
        if wanted - set(rows):
            raise AppError(
                code="department_not_recommended",
                message="Please choose from the recommended departments.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        new = [row for i, row in rows.items() if i in wanted and not row.proposal_hash]
        facts = build_case_facts(ctx.case, await _approved_documents(session, case_id))
        policies = await _active_policies(session)
        allowed: dict[str, list[CaseFact]] = {}
        for row in new:
            permitted = _allowed_facts(facts, row.department, policies)
            if not permitted:
                raise _conflict(
                    "nothing_shareable",
                    f"School rules do not allow sharing this case with "
                    f"{row.department.department_name}. Please leave it unselected.",
                )
            allowed[row.department.department_code] = permitted
        infos = [_info(row.department) for row in new]
        await session.commit()

    proposals = {}
    if infos:
        result = await engine.propose_sharing(departments=infos, allowed=allowed)
        proposals = {p.department_code: p for p in result.departments}

    async with _database(session):
        ctx = await _open(session, case_id, actor, lock=True)
        plan = _editable(ctx)
        if plan.id != plan_id:
            raise _conflict("plan_changed", "Your choices changed in another window. Please retry.")
        for row in plan.departments:
            row.is_selected = row.department_id in wanted
            if not row.is_selected:
                row.decision, row.decided_hash = "pending", None
                row.decided_at, row.decided_by = None, None
            proposal = proposals.get(row.department.department_code)
            if proposal and not row.proposal_hash:
                # Shared text is copied from the case itself, never from the model.
                source = {f.id: f for f in allowed[row.department.department_code]}
                row.expected_help = proposal.expected_help
                row.proposed_items = [
                    {
                        "factId": item.fact_id,
                        "label": source[item.fact_id].label,
                        "text": source[item.fact_id].text,
                        "whyRelevant": item.why_relevant,
                    }
                    for item in proposal.items
                ]
                row.proposal_hash = _proposal_hash(row)
        plan.status = "proposed"
        session.add(
            _log(
                case_id,
                "journey_departments_selected",
                actor,
                version=plan.version,
                departments=[
                    r.department.department_code for r in plan.departments if r.is_selected
                ],
            )
        )
        await session.commit()


async def decide_sharing(
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    *,
    department_id: uuid.UUID,
    decision: str,
    proposal_hash: str,
) -> None:
    async with _database(session):
        ctx = await _open(session, case_id, actor, lock=True)
        plan = _editable(ctx)
        row = next(
            (r for r in plan.departments if r.department_id == department_id and r.is_selected),
            None,
        )
        if row is None:
            raise _conflict("department_not_selected", "Please select this department first.")
        if row.proposal_hash != proposal_hash:
            raise _conflict(
                "proposal_changed",
                "This information has changed. Please review it again before deciding.",
            )
        if row.decision == decision:
            await session.commit()
            return
        row.decision = decision
        row.decided_hash = proposal_hash
        row.decided_at = datetime.now(UTC)
        row.decided_by = actor.actor_id
        session.add(
            _log(
                case_id,
                "journey_sharing_decision",
                actor,
                version=plan.version,
                department=row.department.department_code,
                decision=decision,
                proposal_hash=proposal_hash,
            )
        )
        await session.commit()


async def approve_sharing(
    session: AsyncSession, case_id: uuid.UUID, actor: AuthenticatedActor, plan_id: uuid.UUID
) -> None:
    async with _database(session):
        ctx = await _open(session, case_id, actor, lock=True)
        plan = ctx.sharing
        if plan is None or plan.id != plan_id:
            raise _conflict("plan_changed", "Your choices changed. Please review them again.")
        if plan.status == "approved":
            await session.commit()
            return
        selected = [r for r in plan.departments if r.is_selected]
        if not selected or any(r.decision == "pending" for r in selected):
            raise _conflict(
                "decisions_missing", "Please decide about every selected department first."
            )
        approved = [r for r in selected if r.decision == "approved"]
        if not approved:
            raise _conflict(
                "nothing_approved",
                "Approve sharing with at least one department so we can plan your support.",
            )

        # Re-derive everything from the case and current rules before anything is released.
        facts = build_case_facts(ctx.case, await _approved_documents(session, case_id))
        policies = await _active_policies(session)
        now = datetime.now(UTC)
        for row in approved:
            permitted = {f.id: f.text for f in _allowed_facts(facts, row.department, policies)}
            current = all(permitted.get(i["factId"]) == i["text"] for i in row.proposed_items)
            unchanged = row.decided_hash == row.proposal_hash == _proposal_hash(row)
            if not (row.department.is_active and current and unchanged):
                raise _conflict(
                    "proposal_outdated",
                    f"The information for {row.department.department_name} is out of date. "
                    "Please go back, unselect that department and continue without it.",
                )
            row.approved_snapshot = {
                "planVersion": plan.version,
                "proposalHash": row.proposal_hash,
                "problemAddressed": row.problem_addressed,
                "expectedHelp": row.expected_help,
                "items": row.proposed_items,
            }
        plan.status = "approved"
        plan.approved_at = now
        plan.approved_by = actor.actor_id
        session.add(
            _log(
                case_id,
                "journey_sharing_approved",
                actor,
                version=plan.version,
                approved=[r.department.department_code for r in approved],
                rejected=[
                    r.department.department_code for r in selected if r.decision == "rejected"
                ],
            )
        )
        await session.commit()


async def restart_sharing(
    session: AsyncSession, case_id: uuid.UUID, actor: AuthenticatedActor
) -> None:
    """Withdraw the current approval and start a new version from the same recommendations.

    Departments lose access immediately. The old version, roadmap and any recorded progress
    stay in the database as history.
    """
    async with _database(session):
        ctx = await _open(session, case_id, actor, lock=True)
        old = ctx.sharing
        if old is None or old.status != "approved":
            await session.commit()
            return
        now = datetime.now(UTC)
        old.status, old.superseded_at = "superseded", now
        if ctx.roadmap:
            ctx.roadmap.status, ctx.roadmap.superseded_at = "superseded", now
        await session.flush()  # Frees the one-active-version slot before the insert below.
        plan = JourneySharingPlan(
            id=uuid.uuid4(),
            case_id=case_id,
            version=await _next_version(session, JourneySharingPlan, case_id),
            status="recommended",
            model_name=old.model_name,
            prompt_version=old.prompt_version,
            created_by=actor.actor_id,
        )
        session.add(plan)
        await session.flush()
        for row in old.departments:
            if row.department.is_active:
                session.add(
                    JourneySharingDepartment(
                        plan_id=plan.id,
                        department_id=row.department_id,
                        position=row.position,
                        why_relevant=row.why_relevant,
                        problem_addressed=row.problem_addressed,
                        assistance=row.assistance,
                        explanation=row.explanation,
                    )
                )
        session.add(
            _log(
                case_id,
                "journey_sharing_withdrawn",
                actor,
                previous_version=old.version,
                new_version=plan.version,
            )
        )
        await session.commit()


# --- Feature 03: support roadmap -------------------------------------------------------


def _approved_rows(plan: JourneySharingPlan | None) -> list[JourneySharingDepartment]:
    """The only departments and information later steps may use."""
    if plan is None or plan.status != "approved":
        raise _conflict("sharing_not_approved", "Please approve your sharing plan first.")
    return [r for r in plan.departments if r.decision == "approved" and r.approved_snapshot]


_HASHED_ACTION_FIELDS = (
    "action_key",
    "title",
    "description",
    "why_needed",
    "how_it_helps",
    "expected_outcome",
    "deliverable",
    "estimated_days",
    "depends_on",
)


def _roadmap_hash(roadmap: JourneyRoadmap, actions: list[JourneyAction]) -> str:
    return _digest(
        [
            str(roadmap.sharing_plan_id),
            roadmap.problem_statement,
            roadmap.expected_outcome,
            [
                [str(a.department_id), *(getattr(a, f) for f in _HASHED_ACTION_FIELDS)]
                for a in sorted(actions, key=lambda a: a.sequence)
            ],
        ]
    )


async def generate_roadmap(
    session: AsyncSession, case_id: uuid.UUID, actor: AuthenticatedActor, engine: JourneyEngine
) -> None:
    async with _database(session):
        ctx = await _open(session, case_id, actor)
        rows = _approved_rows(ctx.sharing)
        if ctx.roadmap:
            return
        plan_id = ctx.sharing.id  # type: ignore[union-attr]
        approved = [
            ApprovedDepartment(
                info=_info(row.department),
                problem_addressed=row.approved_snapshot["problemAddressed"],
                expected_help=row.approved_snapshot["expectedHelp"],
                shared_items=[i["text"] for i in row.approved_snapshot["items"]],
            )
            for row in rows
            if row.approved_snapshot
        ]
        department_ids = {row.department.department_code: row.department_id for row in rows}
        await session.commit()

    result = await engine.build_roadmap(approved=approved)

    async with _database(session):
        ctx = await _open(session, case_id, actor, lock=True)
        if ctx.sharing is None or ctx.sharing.id != plan_id:
            raise _conflict("plan_changed", "Your sharing choices changed. Please start again.")
        if ctx.roadmap:
            return
        roadmap = JourneyRoadmap(
            id=uuid.uuid4(),
            case_id=case_id,
            sharing_plan_id=plan_id,
            version=await _next_version(session, JourneyRoadmap, case_id),
            status="draft",
            problem_statement=result.problem_statement,
            expected_outcome=result.expected_outcome,
            model_name=engine.model_name,
            prompt_version=engine.prompt_version,
        )
        by_key = {a.action_key: a for a in result.actions}
        actions = [
            JourneyAction(
                roadmap_id=roadmap.id,
                department_id=department_ids[by_key[step.key].department_code],
                sequence=sequence,
                **by_key[step.key].model_dump(exclude={"department_code"}),
            )
            for sequence, step in enumerate(order_steps(roadmap_steps(result.actions)), start=1)
        ]
        roadmap.plan_hash = _roadmap_hash(roadmap, actions)
        session.add(roadmap)
        await session.flush()
        session.add_all(actions)
        session.add(
            _log(
                case_id,
                "journey_roadmap_generated",
                actor,
                version=roadmap.version,
                sharing_plan_version=ctx.sharing.version,
                actions=len(actions),
            )
        )
        await session.commit()


async def approve_roadmap(
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    *,
    roadmap_id: uuid.UUID,
    plan_hash: str,
) -> None:
    """Lock the exact roadmap the student saw and turn it into a dated timeline."""
    async with _database(session):
        ctx = await _open(session, case_id, actor, lock=True)
        permitted = {row.department_id for row in _approved_rows(ctx.sharing)}
        roadmap = ctx.roadmap
        if (
            roadmap is None
            or ctx.sharing is None
            or roadmap.id != roadmap_id
            or roadmap.sharing_plan_id != ctx.sharing.id
            or not plan_hash == roadmap.plan_hash == _roadmap_hash(roadmap, roadmap.actions)
            or any(a.department_id not in permitted for a in roadmap.actions)
        ):
            raise _conflict("roadmap_changed", "This roadmap changed. Please review it again.")
        if roadmap.status == "approved":
            await session.commit()
            return
        now = datetime.now(UTC)
        by_key = {a.action_key: a for a in roadmap.actions}
        for step in build_schedule(
            roadmap_steps(roadmap.actions), approved_at=now, timezone=settings.app_timezone
        ):
            by_key[step.key].planned_start = step.start
            by_key[step.key].planned_end = step.end
        roadmap.status = "approved"
        roadmap.approved_at = now
        roadmap.approved_by = actor.actor_id
        session.add(
            _log(
                case_id,
                "journey_roadmap_approved",
                actor,
                version=roadmap.version,
                plan_hash=plan_hash,
                sharing_plan_version=ctx.sharing.version,
            )
        )
        await session.commit()


# --- Feature 04: outcome and email -----------------------------------------------------


def _approved_roadmap(ctx: _Context) -> JourneyRoadmap:
    _approved_rows(ctx.sharing)
    if ctx.roadmap is None or ctx.roadmap.status != "approved":
        raise _conflict("roadmap_not_approved", "Please approve your support roadmap first.")
    return ctx.roadmap


async def ensure_outcome(
    session: AsyncSession, case_id: uuid.UUID, actor: AuthenticatedActor, engine: JourneyEngine
) -> uuid.UUID:
    """Return the summary for the current state, writing a new one only if progress changed."""
    async with _database(session):
        ctx = await _open(session, case_id, actor)
        roadmap = _approved_roadmap(ctx)
        existing = await _current_outcome(session, roadmap)
        if existing:
            return existing.id
        actions = sorted(roadmap.actions, key=lambda a: a.sequence)
        state = _outcome_state(roadmap)
        done = [a for a in actions if a.status == "completed"]
        started = any(a.status != "planned" for a in actions)
        all_done = len(done) == len(actions)
        plan = {
            "expected_outcome": roadmap.expected_outcome,
            "actions": [
                {
                    "department": a.department.department_name,
                    "title": a.title,
                    "what_it_will_do": a.description,
                    "aims_for": a.expected_outcome,
                    "status": a.status.replace("_", " "),
                }
                for a in actions
            ],
        }
        work: dict[str, list[str]] = {}
        for action in actions:
            work.setdefault(action.department.department_name, []).append(action.title)
        results = [
            VerifiedResult(
                department=a.department.department_name,
                action=a.title,
                result=a.result_summary or "",
                completedAt=_utc(a.actual_completed_at),  # type: ignore[arg-type]
            )
            for a in done
        ]
        summary = _summary(ctx.case)
        await session.commit()

    written = await engine.write_outcome(summary=summary, plan=plan, all_completed=all_done)
    # Phase, departments and results come from records; the model only writes the prose.
    content = {
        "phase": "completed" if all_done else "in_progress" if started else "planned",
        "problem": written.problem,
        "supportPathway": written.support_pathway,
        "departments": [
            OutcomeDepartment(name=name, work=titles).model_dump() for name, titles in work.items()
        ],
        "verifiedResults": [r.model_dump(mode="json") for r in results],
        "nextSteps": written.next_steps,
        "goodToKnow": written.good_to_know,
    }

    async with _database(session):
        ctx = await _open(session, case_id, actor, lock=True)
        roadmap = _approved_roadmap(ctx)
        if _outcome_state(roadmap) != state:
            raise _conflict(
                "progress_changed", "Your case was just updated. Please refresh to see the latest."
            )
        existing = await _current_outcome(session, roadmap)
        if existing:
            return existing.id
        outcome = JourneyOutcome(
            id=uuid.uuid4(),
            case_id=case_id,
            roadmap_id=roadmap.id,
            state_hash=state,
            content=content,
            model_name=engine.model_name,
            prompt_version=engine.prompt_version,
        )
        session.add(outcome)
        session.add(_log(case_id, "journey_outcome_written", actor, phase=content["phase"]))
        await session.commit()
        return outcome.id


_PHASE_LINES = {
    "planned": "Your support is planned. No department has reported progress yet.",
    "in_progress": "Your support is under way. Confirmed results are listed separately.",
    "completed": "Every planned step has been recorded as completed.",
}
_STATUS_WORDS = {
    "planned": "Planned",
    "awaiting_update": "Awaiting department update",
    "in_progress": "In progress",
    "completed": "Completed",
}


def render_outcome_email(outcome: OutcomeView, roadmap: RoadmapView, timezone: str) -> str:
    tz = ZoneInfo(timezone)

    def day(value: datetime | None) -> str:
        return f"{value.astimezone(tz):%d %b %Y}" if value else "to be confirmed"

    lines = [
        "Hello,",
        "",
        "Here is your support summary from LOOPBACK.",
        "",
        f"STATUS: {_PHASE_LINES[outcome.phase]}",
        "",
        "WHAT YOU TOLD US",
        outcome.problem,
        "",
        "HOW YOU WILL BE SUPPORTED",
        outcome.supportPathway,
        "",
        "YOUR TIMELINE",
    ]
    for action in roadmap.actions:
        when = (
            f"completed {day(action.actualCompletedAt)}"
            if action.actualCompletedAt
            else f"planned {day(action.plannedStart)} to {day(action.plannedEnd)}"
        )
        lines.append(
            f"- {action.departmentName}: {action.title} [{_STATUS_WORDS[action.status]}, {when}]"
        )
    if outcome.verifiedResults:
        lines += ["", "CONFIRMED RESULTS"]
        lines += [f"- {r.department}: {r.result}" for r in outcome.verifiedResults]
    lines += ["", "NEXT STEPS", *(f"- {s}" for s in outcome.nextSteps)]
    lines += ["", "GOOD TO KNOW", *(f"- {s}" for s in outcome.goodToKnow)]
    lines += [
        "",
        "Planned dates are estimates and may change. Planned support is not a guarantee of "
        "a particular decision.",
        "",
        "LOOPBACK Student Support",
    ]
    return "\n".join(lines)


async def email_outcome(
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    engine: JourneyEngine,
    settings: Settings,
) -> None:
    """Send the current summary once to the saved address."""
    async with _database(session):
        ctx = await _open(session, case_id, actor)
        _approved_roadmap(ctx)
        if not ctx.case.student_email:
            raise _conflict(
                "student_email_missing",
                "There is no email address saved for this case. Ask your coordinator to add one "
                "on the Understand page, then try again.",
            )
        await session.commit()
    configured, _ = check_email_provider_configuration(settings)
    if not configured:
        raise AppError(
            code="email_provider_unavailable",
            message=(
                "Email could not be sent because sending is not set up on this system yet. "
                "Your summary is still saved here."
            ),
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details={"missing_settings": missing_email_settings(settings)},
        )

    outcome_id = await ensure_outcome(session, case_id, actor, engine)

    async with _database(session):
        ctx = await _open(session, case_id, actor, lock=True)
        roadmap = _approved_roadmap(ctx)
        recipient = ctx.case.student_email
        outcome = await _current_outcome(session, roadmap)
        if outcome is None or outcome.id != outcome_id or not recipient or not ctx.sharing:
            raise _conflict(
                "progress_changed", "Your case was just updated. Please refresh and try again."
            )
        delivery = await _delivery(session, outcome, recipient)
        if delivery and delivery.status == "sent":
            await session.commit()
            return
        if delivery and _delivery_status(delivery) == "sending":
            raise _conflict("email_in_progress", "Your email is already being sent.")
        if delivery is None:
            delivery = JourneyEmailDelivery(
                id=uuid.uuid4(),
                case_id=case_id,
                outcome_id=outcome.id,
                recipient=recipient,
                attempts=0,
                requested_by=actor.actor_id,
            )
            session.add(delivery)
        # Committed before sending, so a second click cannot start a second send.
        delivery.status = "sending"
        delivery.attempts += 1
        delivery.last_attempt_at = datetime.now(UTC)
        delivery.error_detail = None
        delivery_id, attempt = delivery.id, delivery.attempts
        body = render_outcome_email(
            OutcomeView(
                outcomeId=outcome.id, createdAt=_utc(outcome.created_at), **outcome.content
            ),
            _roadmap_view(roadmap, ctx.sharing, settings),
            settings.app_timezone,
        )
        await session.commit()

    result = await dispatch_email_via_provider(
        settings=settings,
        to_address=recipient,
        subject="Your LOOPBACK support summary",
        body_text=body,
        idempotency_key=str(delivery_id),
    )

    async with _database(session):
        saved = await session.get(
            JourneyEmailDelivery, delivery_id, with_for_update=True, populate_existing=True
        )
        # A slow failure must not overwrite a newer attempt, but a success always counts.
        if saved and (result.delivered or saved.attempts == attempt):
            saved.status = "sent" if result.delivered else "failed"
            saved.provider_name = result.provider_name
            saved.provider_message_id = result.message_id
            saved.error_detail = result.error_detail
            saved.sent_at = datetime.now(UTC) if result.delivered else None
        session.add(
            _log(
                case_id,
                "journey_email_sent" if result.delivered else "journey_email_failed",
                actor,
                delivery_id=str(delivery_id),
                attempt=attempt,
                provider=result.provider_name,
            )
        )
        await session.commit()
    if not result.delivered:
        raise AppError(
            code="email_not_sent",
            message="Email could not be sent. Please try again later.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )


# --- Staff only ------------------------------------------------------------------------


def _contact_view(case: Case) -> StudentContactResponse:
    return StudentContactResponse(
        maskedEmail=mask_email(case.student_email),
        linkedToStudent=case.student_actor_id is not None,
    )


async def get_student_contact(session: AsyncSession, case_id: uuid.UUID) -> StudentContactResponse:
    async with _database(session):
        return _contact_view(await _load_case(session, case_id))


async def save_student_contact(
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    payload: StudentContactRequest,
) -> StudentContactResponse:
    async with _database(session):
        case = await _load_case(session, case_id, lock=True)
        if "email" in payload.model_fields_set:
            case.student_email = payload.email
        if payload.studentId:
            case.student_actor_id = f"student:{payload.studentId.strip()}"
        session.add(
            _log(
                case_id,
                "student_contact_updated",
                actor,
                has_email=case.student_email is not None,
                linked=case.student_actor_id is not None,
            )
        )
        await session.commit()
        return _contact_view(case)


async def _officer_department(
    session: AsyncSession, case_id: uuid.UUID, actor: AuthenticatedActor
) -> tuple[JourneySharingPlan, JourneySharingDepartment]:
    """Resolve the officer's own approved row, or refuse without revealing anything else."""
    plan = await _active_sharing(session, case_id)
    if actor.department_verified and plan is not None and plan.status == "approved":
        for row in _approved_rows(plan):
            if row.department.department_code.lower() == actor.department_code:
                return plan, row
    raise AppError(
        code="department_access_denied",
        message="The student has not approved sharing this case with your department.",
        status_code=status.HTTP_403_FORBIDDEN,
    )


async def get_department_view(
    session: AsyncSession, case_id: uuid.UUID, actor: AuthenticatedActor
) -> DepartmentViewResponse:
    async with _database(session):
        plan, row = await _officer_department(session, case_id, actor)
        roadmap = await _active_roadmap(session, case_id)
    now = datetime.now(UTC)
    snapshot = row.approved_snapshot or {}
    actions = roadmap.actions if roadmap and roadmap.status == "approved" else []
    return DepartmentViewResponse(
        caseId=case_id,
        departmentName=row.department.department_name,
        approvedAt=_utc(plan.approved_at),  # type: ignore[arg-type]
        expectedHelp=snapshot["expectedHelp"],
        items=_items_view(snapshot["items"]),
        actions=[
            DepartmentAction(
                actionId=a.id,
                title=a.title,
                description=a.description,
                deliverable=a.deliverable,
                status=_timeline_status(a, now),  # type: ignore[arg-type]
                plannedStart=_opt_utc(a.planned_start),
                plannedEnd=_opt_utc(a.planned_end),
            )
            for a in actions
            if a.department_id == row.department_id
        ],
    )


async def record_action_update(
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    action_id: uuid.UUID,
    payload: ActionUpdateRequest,
) -> None:
    """The only way an action moves forward: a department reports what really happened."""
    async with _database(session):
        await _load_case(session, case_id, lock=True)
        _, row = await _officer_department(session, case_id, actor)
        roadmap = await _active_roadmap(session, case_id)
        actions = roadmap.actions if roadmap and roadmap.status == "approved" else []
        action = next(
            (a for a in actions if a.id == action_id and a.department_id == row.department_id),
            None,
        )
        if action is None:
            raise AppError(
                code="action_not_found",
                message="This action was not found for your department.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if action.status == "completed":
            raise _conflict("action_completed", "This action is already recorded as completed.")
        now = datetime.now(UTC)
        action.actual_started_at = action.actual_started_at or now
        action.status = payload.status
        if payload.status == "completed":
            action.actual_completed_at = now
            action.result_summary = payload.note
        session.add(
            JourneyActionUpdate(
                action_id=action.id,
                status=payload.status,
                note=payload.note,
                recorded_by=actor.actor_id,
                recorded_role=actor.role,
            )
        )
        session.add(
            _log(
                case_id,
                "journey_action_updated",
                actor,
                action_id=str(action.id),
                department=actor.department_code,
                status=payload.status,
            )
        )
        await session.commit()


async def has_journey_decision(
    session: AsyncSession, *, case_id: uuid.UUID | None, plan_id: uuid.UUID | None
) -> bool:
    """Whether the student has ever made a final sharing choice in this journey."""
    target = (
        select(SharingPlan.case_id).where(SharingPlan.id == plan_id).scalar_subquery()
        if case_id is None
        else case_id
    )
    statement = (
        select(JourneySharingPlan.id)
        .where(JourneySharingPlan.case_id == target, JourneySharingPlan.approved_at.is_not(None))
        .limit(1)
    )
    async with _database(session):
        return (await session.execute(statement)).scalar_one_or_none() is not None
