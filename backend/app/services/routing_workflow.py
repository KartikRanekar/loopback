from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import AuthenticatedActor
from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import Case, CaseActivity
from app.db.models_consent import Consent, Department, SharingPlan, SharingPlanItem
from app.db.models_routing import SupportPlan, SupportPlanTask
from app.schemas.routing import (
    DepartmentRoutingNodeSchema,
    RoutingPlanDraftUpdateRequest,
    RoutingPolicyEvidence,
    RoutingSummarySchema,
    RoutingWorkspaceResponse,
    SupportPlanTaskSchema,
)
from app.services.routing_engine import (
    RoutingEvaluationResult,
    evaluate_department_routing,
)
from app.services.routing_rag import RagRetrievalResult, retrieve_institutional_knowledge


async def _load_routing_context(
    session: AsyncSession,
    case_id: uuid.UUID,
) -> tuple[
    Case,
    list[Department],
    SharingPlan | None,
    Consent | None,
    SupportPlan | None,
]:
    try:
        case_res = await session.execute(select(Case).where(Case.id == case_id))
        case = case_res.scalar_one_or_none()
        if case is None:
            raise AppError(
                code="case_not_found",
                message=f"Case '{case_id}' was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        depts_res = await session.execute(
            select(Department)
            .options(selectinload(Department.access_rules))
            .order_by(Department.department_name.asc())
        )
        departments = list(depts_res.scalars().all())

        # Prefer latest approved sharing plan; fall back to latest sharing plan
        approved_plan_res = await session.execute(
            select(SharingPlan)
            .where(
                SharingPlan.case_id == case_id,
                SharingPlan.approved_at.is_not(None),
            )
            .options(
                selectinload(SharingPlan.items).selectinload(SharingPlanItem.department)
            )
            .order_by(SharingPlan.approved_at.desc(), SharingPlan.created_at.desc())
            .limit(1)
        )
        latest_plan = approved_plan_res.scalar_one_or_none()
        if latest_plan is None:
            any_plan_res = await session.execute(
                select(SharingPlan)
                .where(SharingPlan.case_id == case_id)
                .options(
                    selectinload(SharingPlan.items).selectinload(
                        SharingPlanItem.department
                    )
                )
                .order_by(SharingPlan.created_at.desc())
                .limit(1)
            )
            latest_plan = any_plan_res.scalar_one_or_none()

        consent_res = await session.execute(
            select(Consent)
            .where(Consent.case_id == case_id)
            .order_by(Consent.created_at.desc())
            .limit(1)
        )
        latest_consent = consent_res.scalar_one_or_none()

        sp_res = await session.execute(
            select(SupportPlan)
            .where(SupportPlan.case_id == case_id)
            .options(
                selectinload(SupportPlan.tasks).selectinload(SupportPlanTask.department)
            )
        )
        support_plan = sp_res.scalar_one_or_none()
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load routing data from PostgreSQL.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return case, departments, latest_plan, latest_consent, support_plan


def _run_rag_for_case(
    *,
    case: Case,
    departments: list[Department],
    settings: Settings,
) -> RagRetrievalResult:
    effective: dict[str, Any] = case.reviewed_data or case.extracted_data or {}
    reqs = [
        str(r.get("requirement") or "")
        for r in (effective.get("support_requirements") or [])
        if isinstance(r, dict)
    ]
    query_text = " ".join(
        [str(effective.get("problem_summary") or ""), *reqs]
    ).strip()
    dept_codes = [d.department_code for d in departments if d.is_active]
    return retrieve_institutional_knowledge(
        settings=settings,
        query_text=query_text,
        department_codes=dept_codes,
    )


def _serialize_task(
    task: SupportPlanTask,
    node_by_dept: dict[str, DepartmentRoutingNodeSchema],
) -> SupportPlanTaskSchema:
    dept_id_str = str(task.department_id)
    node = node_by_dept.get(dept_id_str)
    dept_name = (
        task.department.department_name
        if task.department is not None
        else (node.departmentName if node else "Department")
    )
    permitted = (
        node.permittedInformation
        if node is not None
        else [str(c).replace("_", " ") for c in (task.permitted_categories or [])]
    )
    ev_refs = [
        RoutingPolicyEvidence.model_validate(ev)
        for ev in (task.evidence_references or [])
    ]
    return SupportPlanTaskSchema(
        id=str(task.id),
        departmentId=dept_id_str,
        departmentName=dept_name,
        role=task.role,  # type: ignore[arg-type]
        sequenceOrder=task.sequence_order,
        taskTitle=task.task_title,
        requirementAddressed=task.requirement_addressed,
        taskDescription=task.task_description,
        selectionRationale=task.selection_rationale,
        priority=task.priority,
        permittedInformation=permitted,
        dependsOnTaskIds=[str(x) for x in (task.depends_on_task_ids or [])],
        conditionNote=task.condition_note,
        evidenceReferences=ev_refs,
        taskStatus=task.task_status,  # type: ignore[arg-type]
        createdAt=task.created_at,
        updatedAt=task.updated_at,
    )


def _build_workspace_response(
    *,
    case: Case,
    evaluation: RoutingEvaluationResult,
    rag_result: RagRetrievalResult,
    support_plan: SupportPlan | None,
) -> RoutingWorkspaceResponse:
    node_by_dept = {node.id: node for node in evaluation.nodes}
    tasks = (
        [
            _serialize_task(task, node_by_dept)
            for task in sorted(support_plan.tasks, key=lambda t: t.sequence_order)
        ]
        if support_plan is not None
        else []
    )

    # Mark nodes included if they appear in persisted tasks
    if tasks:
        task_dept_ids = {t.departmentId for t in tasks}
        updated_nodes: list[DepartmentRoutingNodeSchema] = []
        for n in evaluation.nodes:
            updated_nodes.append(
                n.model_copy(update={"includedInPlan": n.id in task_dept_ids})
            )
        nodes = updated_nodes
    else:
        nodes = evaluation.nodes

    validation_ok = evaluation.validation_status == "passed"
    has_tasks = len(tasks) > 0
    is_approved = (
        support_plan is not None
        and support_plan.plan_status == "approved_for_feature_04"
        and support_plan.approved_at is not None
        and validation_ok
    )

    blocking_reasons = list(evaluation.blocking_reasons)
    if validation_ok and not has_tasks:
        blocking_reasons.append(
            "Generate or save at least one permitted departmental task "
            "before approving the support plan."
        )

    recommendations_count = sum(
        1 for n in nodes if n.sharingReadiness in {"ready", "partial"}
    )

    return RoutingWorkspaceResponse(
        caseId=case.id,
        planId=support_plan.id if support_plan else None,
        planVersion=support_plan.plan_version if support_plan else 0,
        planStatus=support_plan.plan_status if support_plan else None,  # type: ignore[arg-type]
        approvedAt=support_plan.approved_at if support_plan else None,
        approvedBy=support_plan.approved_by if support_plan else None,
        approvalNote=support_plan.approval_note if support_plan else None,
        knowledgeBaseStatus=rag_result.status,
        summary=RoutingSummarySchema(
            verifiedRequirementsCount=len(evaluation.verified_requirements),
            recommendationsCount=recommendations_count,
            knowledgeSourcesCount=len(rag_result.consulted_sources),
            validationStatus="Passed" if validation_ok else "Blocked",
            directoryFreshness=evaluation.directory_freshness,
        ),
        nodes=nodes,
        consultedSources=rag_result.consulted_sources,
        planTasks=tasks,
        planApproved=is_approved,
        canApprovePlan=validation_ok and has_tasks and not is_approved,
        canProceedToFollowThrough=is_approved,
        blockingReasons=blocking_reasons,
    )


async def get_routing_workspace(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    settings: Settings,
) -> RoutingWorkspaceResponse:
    case, departments, latest_plan, latest_consent, support_plan = (
        await _load_routing_context(session, case_id)
    )
    rag_result = _run_rag_for_case(
        case=case, departments=departments, settings=settings
    )
    evaluation = evaluate_department_routing(
        case=case,
        departments=departments,
        latest_sharing_plan=latest_plan,
        latest_consent=latest_consent,
        rag_result=rag_result,
    )
    return _build_workspace_response(
        case=case,
        evaluation=evaluation,
        rag_result=rag_result,
        support_plan=support_plan,
    )


async def generate_and_persist_routing_plan(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
) -> RoutingWorkspaceResponse:
    case, departments, latest_plan, latest_consent, support_plan = (
        await _load_routing_context(session, case_id)
    )
    rag_result = _run_rag_for_case(
        case=case, departments=departments, settings=settings
    )
    evaluation = evaluate_department_routing(
        case=case,
        departments=departments,
        latest_sharing_plan=latest_plan,
        latest_consent=latest_consent,
        rag_result=rag_result,
    )

    if evaluation.validation_status != "passed":
        raise AppError(
            code="invalid_case_state",
            message=(
                "Cannot generate a support plan while prerequisites are unmet: "
                + "; ".join(evaluation.blocking_reasons)
            ),
            status_code=status.HTTP_409_CONFLICT,
            details={"blocking_reasons": evaluation.blocking_reasons},
        )

    now = datetime.now(UTC)
    snapshots = [n.model_dump(mode="json") for n in evaluation.nodes]
    sources_dump = [s.model_dump(mode="json") for s in rag_result.consulted_sources]

    if support_plan is None:
        support_plan = SupportPlan(
            id=uuid.uuid4(),
            case_id=case.id,
            sharing_plan_id=latest_plan.id if latest_plan else None,
            plan_status="validated",
            plan_version=1,
            validation_status="passed",
            blocking_reasons=[],
            recommendations_snapshot=snapshots,
            consulted_sources=sources_dump,
            directory_freshness=evaluation.directory_freshness,
            created_by=actor.actor_id,
        )
        session.add(support_plan)
    else:
        support_plan.sharing_plan_id = latest_plan.id if latest_plan else None
        support_plan.plan_status = "validated"
        support_plan.plan_version = support_plan.plan_version + 1
        support_plan.validation_status = "passed"
        support_plan.blocking_reasons = []
        support_plan.recommendations_snapshot = snapshots
        support_plan.consulted_sources = sources_dump
        support_plan.directory_freshness = evaluation.directory_freshness
        support_plan.approved_at = None
        support_plan.approved_by = None
        support_plan.approval_note = None
        support_plan.updated_at = now

    # Preserve coordinator-edited draft tasks if present; otherwise build idempotent proposed tasks
    has_draft_tasks = any(
        t.task_status == "draft" for t in (support_plan.tasks or [])
    )
    if not has_draft_tasks:
        support_plan.tasks.clear()
        await session.flush()
        eligible_nodes = [
            n
            for n in evaluation.nodes
            if n.sharingReadiness in {"ready", "partial"}
        ]
        for seq, node in enumerate(eligible_nodes, start=1):
            session.add(
                SupportPlanTask(
                    id=uuid.uuid4(),
                    support_plan_id=support_plan.id,
                    department_id=uuid.UUID(node.id),
                    role=node.role,
                    sequence_order=seq,
                    task_title=f"{node.departmentName}: Support Coordination",
                    requirement_addressed=node.requirementAddressed[:500],
                    task_description=node.proposedTask,
                    selection_rationale=node.selectionRationale,
                    priority=node.priorityRank,
                    permitted_categories=node.permittedInformation,
                    depends_on_task_ids=[],
                    condition_note=None,
                    evidence_references=[
                        ev.model_dump(mode="json") for ev in node.policyEvidence
                    ],
                    task_status="proposed",
                )
            )

    session.add(
        CaseActivity(
            case_id=case.id,
            event_type="routing_plan_generated",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={
                "support_plan_id": str(support_plan.id),
                "plan_version": support_plan.plan_version,
                "knowledge_status": rag_result.status,
            },
        )
    )

    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist generated support plan.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return await get_routing_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def save_routing_plan_draft(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    payload: RoutingPlanDraftUpdateRequest,
) -> RoutingWorkspaceResponse:
    case, departments, latest_plan, latest_consent, support_plan = (
        await _load_routing_context(session, case_id)
    )
    rag_result = _run_rag_for_case(
        case=case, departments=departments, settings=settings
    )
    evaluation = evaluate_department_routing(
        case=case,
        departments=departments,
        latest_sharing_plan=latest_plan,
        latest_consent=latest_consent,
        rag_result=rag_result,
    )

    if evaluation.validation_status != "passed":
        raise AppError(
            code="invalid_case_state",
            message=(
                "Cannot save support plan draft while prerequisites are unmet: "
                + "; ".join(evaluation.blocking_reasons)
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    node_by_dept = {n.id: n for n in evaluation.nodes}
    dept_by_id = {d.id: d for d in departments if d.is_active}

    for task_in in payload.planTasks:
        dept = dept_by_id.get(task_in.departmentId)
        if dept is None:
            raise AppError(
                code="department_not_found",
                message=f"Department '{task_in.departmentId}' is not active or does not exist.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        node = node_by_dept.get(str(task_in.departmentId))
        if node is None or node.sharingReadiness not in {"ready", "partial"}:
            raise AppError(
                code="invalid_case_state",
                message=(
                    f"Department '{dept.department_name}' is not authorized in the "
                    "approved Feature 02 sharing plan."
                ),
                status_code=status.HTTP_409_CONFLICT,
            )

    now = datetime.now(UTC)
    if support_plan is None:
        support_plan = SupportPlan(
            id=uuid.uuid4(),
            case_id=case.id,
            sharing_plan_id=latest_plan.id if latest_plan else None,
            plan_status="draft",
            plan_version=1,
            validation_status="passed",
            blocking_reasons=[],
            recommendations_snapshot=[n.model_dump(mode="json") for n in evaluation.nodes],
            consulted_sources=[s.model_dump(mode="json") for s in rag_result.consulted_sources],
            directory_freshness=evaluation.directory_freshness,
            created_by=actor.actor_id,
        )
        session.add(support_plan)
    else:
        support_plan.sharing_plan_id = latest_plan.id if latest_plan else None
        support_plan.plan_status = "draft"
        support_plan.plan_version = support_plan.plan_version + 1
        support_plan.validation_status = "passed"
        support_plan.blocking_reasons = []
        support_plan.approved_at = None
        support_plan.approved_by = None
        support_plan.approval_note = None
        support_plan.updated_at = now

    # Resolve client temp IDs -> real UUIDs cleanly while preserving valid existing UUIDs
    id_map: dict[str, uuid.UUID] = {}
    for task_in in payload.planTasks:
        try:
            parsed = uuid.UUID(task_in.id)
            id_map[task_in.id] = parsed
        except ValueError:
            id_map[task_in.id] = uuid.uuid4()

    support_plan.tasks.clear()
    await session.flush()

    ordered_tasks = sorted(payload.planTasks, key=lambda t: t.sequenceOrder)
    for idx, task_in in enumerate(ordered_tasks, start=1):
        new_id = id_map[task_in.id]
        node = node_by_dept[str(task_in.departmentId)]
        resolved_deps = [
            str(id_map.get(dep, dep))
            for dep in task_in.dependsOnTaskIds
            if dep != task_in.id
        ]
        session.add(
            SupportPlanTask(
                id=new_id,
                support_plan_id=support_plan.id,
                department_id=task_in.departmentId,
                role=task_in.role,
                sequence_order=idx,
                task_title=(
                    (task_in.taskTitle or "").strip()
                    or f"{node.departmentName}: Support Task #{idx}"
                )[:200],
                requirement_addressed=(
                    (task_in.requirementAddressed or "").strip()
                    or node.requirementAddressed
                )[:500],
                task_description=task_in.taskDescription,
                selection_rationale=(
                    (task_in.selectionRationale or "").strip()
                    or node.selectionRationale
                ),
                priority=task_in.priority or idx,
                permitted_categories=node.permittedInformation,
                depends_on_task_ids=resolved_deps,
                condition_note=(task_in.conditionNote or "").strip() or None,
                evidence_references=[
                    ev.model_dump(mode="json") for ev in node.policyEvidence
                ],
                task_status="draft",
            )
        )

    session.add(
        CaseActivity(
            case_id=case.id,
            event_type="routing_plan_draft_saved",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={
                "support_plan_id": str(support_plan.id),
                "plan_version": support_plan.plan_version,
                "tasks_count": len(ordered_tasks),
            },
        )
    )

    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to save support plan draft.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return await get_routing_workspace(
        session=session, case_id=case_id, settings=settings
    )


async def approve_routing_plan(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    approval_note: str | None = None,
) -> RoutingWorkspaceResponse:
    case, departments, latest_plan, latest_consent, support_plan = (
        await _load_routing_context(session, case_id)
    )
    rag_result = _run_rag_for_case(
        case=case, departments=departments, settings=settings
    )
    evaluation = evaluate_department_routing(
        case=case,
        departments=departments,
        latest_sharing_plan=latest_plan,
        latest_consent=latest_consent,
        rag_result=rag_result,
    )

    if evaluation.validation_status != "passed":
        raise AppError(
            code="invalid_case_state",
            message=(
                "Cannot approve support plan: " + "; ".join(evaluation.blocking_reasons)
            ),
            status_code=status.HTTP_409_CONFLICT,
            details={"blocking_reasons": evaluation.blocking_reasons},
        )

    if support_plan is None or not support_plan.tasks:
        raise AppError(
            code="invalid_case_state",
            message=(
                "Generate or save at least one departmental task "
                "before approving the support plan."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    node_by_dept = {n.id: n for n in evaluation.nodes}
    for task in support_plan.tasks:
        node = node_by_dept.get(str(task.department_id))
        if node is None or node.sharingReadiness not in {"ready", "partial"}:
            raise AppError(
                code="invalid_case_state",
                message=(
                    f"Task '{task.task_title}' references a department that is no longer "
                    "authorized or active."
                ),
                status_code=status.HTTP_409_CONFLICT,
            )
        if not (task.task_description or "").strip():
            raise AppError(
                code="invalid_input",
                message="All support plan tasks must have a non-empty description before approval.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

    now = datetime.now(UTC)
    support_plan.plan_status = "approved_for_feature_04"
    support_plan.approved_at = now
    support_plan.approved_by = actor.actor_id
    support_plan.approval_note = (approval_note or "").strip() or None
    support_plan.updated_at = now
    for task in support_plan.tasks:
        task.task_status = "approved"
        task.updated_at = now

    session.add(
        CaseActivity(
            case_id=case.id,
            event_type="routing_plan_approved",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={
                "support_plan_id": str(support_plan.id),
                "plan_version": support_plan.plan_version,
                "tasks_count": len(support_plan.tasks),
            },
        )
    )

    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist support plan approval.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return await get_routing_workspace(
        session=session, case_id=case_id, settings=settings
    )
