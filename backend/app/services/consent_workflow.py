from __future__ import annotations

import uuid
from datetime import UTC, datetime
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
    Consent,
    ConsentAuditHistory,
    ConsentScope,
    Department,
    DepartmentAccessRule,
    InstitutionalPolicy,
    SharingPlan,
    SharingPlanItem,
)
from app.schemas.consent import (
    ConsentAuditHistoryResponse,
    ConsentCreateRequest,
    ConsentRequestCreate,
    ConsentResponse,
    ConsentRevokeRequest,
    ConsentScopeInput,
    ConsentScopeResponse,
    ConsentScopeUpdateRequest,
    DepartmentAccessRuleCreate,
    DepartmentAccessRuleResponse,
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
    ExcludedCategoryInfo,
    InstitutionalPolicyCreate,
    InstitutionalPolicyResponse,
    SharingPlanCreateRequest,
    SharingPlanItemResponse,
    SharingPlanResponse,
)
from app.services.consent_policy_engine import (
    AccessRuleInput,
    ConsentInputData,
    ConsentScopeInputData,
    PolicyRuleInput,
    compute_overall_plan_status,
    evaluate_department_sharing,
    extract_verified_case_categories,
)


def _serialize_access_rule(rule: DepartmentAccessRule) -> DepartmentAccessRuleResponse:
    return DepartmentAccessRuleResponse(
        id=rule.id,
        department_id=rule.department_id,
        role=rule.role,
        information_category=rule.information_category,  # type: ignore[arg-type]
        permitted_purposes=list(rule.permitted_purposes or []),
        is_active=rule.is_active,
        created_at=rule.created_at,
    )


def _serialize_department(dept: Department) -> DepartmentResponse:
    return DepartmentResponse(
        id=dept.id,
        department_code=dept.department_code,
        department_name=dept.department_name,
        description=dept.description,
        is_active=dept.is_active,
        access_rules=[_serialize_access_rule(r) for r in (dept.access_rules or [])],
        created_at=dept.created_at,
        updated_at=dept.updated_at,
    )


def _serialize_policy(pol: InstitutionalPolicy) -> InstitutionalPolicyResponse:
    return InstitutionalPolicyResponse(
        id=pol.id,
        policy_version=pol.policy_version,
        information_category=pol.information_category,  # type: ignore[arg-type]
        department_code=pol.department_code,
        purpose=pol.purpose,
        effect=pol.effect,  # type: ignore[arg-type]
        reason=pol.reason,
        is_active=pol.is_active,
        created_by=pol.created_by,
        created_at=pol.created_at,
    )


def _serialize_scope(scope: ConsentScope) -> ConsentScopeResponse:
    return ConsentScopeResponse(
        id=scope.id,
        consent_id=scope.consent_id,
        department_code=scope.department_code,
        information_category=scope.information_category,  # type: ignore[arg-type]
        permitted_purposes=list(scope.permitted_purposes or []),
        is_granted=scope.is_granted,
        created_at=scope.created_at,
        updated_at=scope.updated_at,
    )


def _serialize_consent(consent: Consent) -> ConsentResponse:
    return ConsentResponse(
        id=consent.id,
        case_id=consent.case_id,
        consent_status=consent.consent_status,  # type: ignore[arg-type]
        granted_at=consent.granted_at,
        expires_at=consent.expires_at,
        revoked_at=consent.revoked_at,
        revocation_reason=consent.revocation_reason,
        consent_version=consent.consent_version,
        consent_source=consent.consent_source,
        recorded_by=consent.recorded_by,
        scopes=[_serialize_scope(s) for s in (consent.scopes or [])],
        created_at=consent.created_at,
        updated_at=consent.updated_at,
    )


def _serialize_audit(entry: ConsentAuditHistory) -> ConsentAuditHistoryResponse:
    return ConsentAuditHistoryResponse(
        id=entry.id,
        consent_id=entry.consent_id,
        case_id=entry.case_id,
        action=entry.action,
        consent_version=entry.consent_version,
        previous_status=entry.previous_status,
        new_status=entry.new_status,
        scopes_snapshot=list(entry.scopes_snapshot or []),
        actor_type=entry.actor_type,
        actor_id=entry.actor_id,
        reason=entry.reason,
        created_at=entry.created_at,
    )


def _serialize_plan_item(item: SharingPlanItem) -> SharingPlanItemResponse:
    dept = item.department
    return SharingPlanItemResponse(
        id=item.id,
        sharing_plan_id=item.sharing_plan_id,
        department_id=item.department_id,
        department_code=dept.department_code if dept else "",
        department_name=dept.department_name if dept else "",
        authorization_status=item.authorization_status,  # type: ignore[arg-type]
        requested_purpose=item.requested_purpose,
        requested_categories=list(item.requested_categories or []),  # type: ignore[arg-type]
        permitted_categories=list(item.permitted_categories or []),  # type: ignore[arg-type]
        filtered_payload=dict(item.filtered_payload or {}),
        excluded_categories=[
            ExcludedCategoryInfo.model_validate(ex)
            for ex in (item.excluded_categories or [])
        ],
        blocked_reasons=list(item.blocked_reasons or []),
        coordinator_note=item.coordinator_note,
        created_at=item.created_at,
    )


def _serialize_plan(plan: SharingPlan) -> SharingPlanResponse:
    return SharingPlanResponse(
        id=plan.id,
        case_id=plan.case_id,
        consent_id=plan.consent_id,
        plan_status=plan.plan_status,  # type: ignore[arg-type]
        policy_version=plan.policy_version,
        generated_at=plan.generated_at,
        created_by=plan.created_by,
        blocked_reasons=list(plan.blocked_reasons or []),
        approved_at=plan.approved_at,
        approved_by=plan.approved_by,
        approval_note=plan.approval_note,
        items=[_serialize_plan_item(it) for it in (plan.items or [])],
        created_at=plan.created_at,
        updated_at=plan.updated_at,
    )


def _scopes_snapshot(scopes: list[ConsentScopeInput] | list[ConsentScope]) -> list[dict[str, Any]]:
    snapshot: list[dict[str, Any]] = []
    for sc in scopes:
        snapshot.append(
            {
                "department_code": sc.department_code,
                "information_category": sc.information_category,
                "permitted_purposes": list(sc.permitted_purposes),
                "is_granted": bool(sc.is_granted),
            }
        )
    return snapshot


async def _load_approved_case(session: AsyncSession, case_id: uuid.UUID) -> Case:
    try:
        res = await session.execute(select(Case).where(Case.id == case_id))
        case = res.scalar_one_or_none()
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Failed to query case record.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if case is None:
        raise AppError(
            code="case_not_found",
            message=f"Case '{case_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if case.status != "approved_for_feature_02":
        raise AppError(
            code="invalid_case_state",
            message=(
                f"Case '{case_id}' is in status '{case.status}' and must be "
                "approved in Feature 01 before Feature 02 consent or sharing operations."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    return case


# --- Departments, RBAC Rules & Institutional Policies ---


async def list_departments(session: AsyncSession) -> list[DepartmentResponse]:
    try:
        res = await session.execute(
            select(Department)
            .options(selectinload(Department.access_rules))
            .order_by(Department.department_name.asc())
        )
        departments = list(res.scalars().all())
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load departments.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    return [_serialize_department(d) for d in departments]


async def create_department(
    *,
    session: AsyncSession,
    payload: DepartmentCreate,
) -> DepartmentResponse:
    dept = Department(
        id=uuid.uuid4(),
        department_code=payload.department_code.strip().lower(),
        department_name=payload.department_name.strip(),
        description=payload.description.strip(),
        is_active=payload.is_active,
    )
    try:
        session.add(dept)
        await session.commit()
        res = await session.execute(
            select(Department)
            .where(Department.id == dept.id)
            .options(selectinload(Department.access_rules))
        )
        saved = res.scalar_one()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(
            code="department_already_exists",
            message=f"Department code '{payload.department_code}' already exists.",
            status_code=status.HTTP_409_CONFLICT,
        ) from exc
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist department.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    return _serialize_department(saved)


async def update_department(
    *,
    session: AsyncSession,
    department_id: uuid.UUID,
    payload: DepartmentUpdate,
) -> DepartmentResponse:
    if (
        payload.department_name is None
        and payload.description is None
        and payload.is_active is None
    ):
        raise AppError(
            code="invalid_input",
            message="Provide at least one field to update on the department.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    try:
        res = await session.execute(
            select(Department)
            .where(Department.id == department_id)
            .options(selectinload(Department.access_rules))
        )
        dept = res.scalar_one_or_none()
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load department.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if dept is None:
        raise AppError(
            code="department_not_found",
            message=f"Department '{department_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if payload.department_name is not None:
        dept.department_name = payload.department_name.strip()
    if payload.description is not None:
        dept.description = payload.description.strip()
    if payload.is_active is not None:
        dept.is_active = payload.is_active
    dept.updated_at = datetime.now(UTC)

    try:
        await session.commit()
        res_refreshed = await session.execute(
            select(Department)
            .where(Department.id == department_id)
            .options(selectinload(Department.access_rules))
        )
        saved = res_refreshed.scalar_one()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to update department.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    return _serialize_department(saved)


async def upsert_department_access_rule(
    *,
    session: AsyncSession,
    department_id: uuid.UUID,
    payload: DepartmentAccessRuleCreate,
) -> DepartmentAccessRuleResponse:
    try:
        dept_res = await session.execute(
            select(Department).where(Department.id == department_id)
        )
        dept = dept_res.scalar_one_or_none()
        if dept is None:
            raise AppError(
                code="department_not_found",
                message=f"Department '{department_id}' was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        existing_res = await session.execute(
            select(DepartmentAccessRule).where(
                DepartmentAccessRule.department_id == department_id,
                DepartmentAccessRule.role == payload.role,
                DepartmentAccessRule.information_category == payload.information_category,
            )
        )
        rule = existing_res.scalar_one_or_none()
        if rule is None:
            rule = DepartmentAccessRule(
                id=uuid.uuid4(),
                department_id=department_id,
                role=payload.role,
                information_category=payload.information_category,
                permitted_purposes=payload.permitted_purposes,
                is_active=payload.is_active,
            )
            session.add(rule)
        else:
            rule.permitted_purposes = payload.permitted_purposes
            rule.is_active = payload.is_active

        await session.commit()
        await session.refresh(rule)
    except AppError:
        raise
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to save department access rule.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return _serialize_access_rule(rule)


async def list_institutional_policies(
    session: AsyncSession,
) -> list[InstitutionalPolicyResponse]:
    try:
        res = await session.execute(
            select(InstitutionalPolicy).order_by(InstitutionalPolicy.created_at.desc())
        )
        policies = list(res.scalars().all())
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load institutional policies.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    return [_serialize_policy(p) for p in policies]


async def create_institutional_policy(
    *,
    session: AsyncSession,
    actor: AuthenticatedActor,
    payload: InstitutionalPolicyCreate,
) -> InstitutionalPolicyResponse:
    policy = InstitutionalPolicy(
        id=uuid.uuid4(),
        policy_version=payload.policy_version,
        information_category=payload.information_category,
        department_code=(
            payload.department_code.strip().lower()
            if payload.department_code
            else None
        ),
        purpose=payload.purpose.strip().lower() if payload.purpose else None,
        effect=payload.effect,
        reason=payload.reason.strip(),
        is_active=payload.is_active,
        created_by=actor.actor_id,
    )
    try:
        session.add(policy)
        await session.commit()
        await session.refresh(policy)
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist institutional policy.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    return _serialize_policy(policy)


# --- Consents & Audit History ---


async def request_student_consent(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    payload: ConsentRequestCreate,
) -> ConsentResponse:
    """Create a pending student consent request initiated by a coordinator.

    Never marks consent as granted; requires explicit student authorization later.
    """
    await _load_approved_case(session, case_id)

    consent_id = uuid.uuid4()
    consent = Consent(
        id=consent_id,
        case_id=case_id,
        consent_status="pending",
        granted_at=None,
        expires_at=payload.expires_at,
        revoked_at=None,
        consent_version=1,
        consent_source="coordinator_consent_request",
        recorded_by=actor.actor_id,
    )

    scope_models = [
        ConsentScope(
            id=uuid.uuid4(),
            consent_id=consent_id,
            department_code=sc.department_code.strip().lower(),
            information_category=sc.information_category,
            permitted_purposes=sc.permitted_purposes,
            is_granted=False,
        )
        for sc in payload.requested_scopes
    ]

    audit_entry = ConsentAuditHistory(
        id=uuid.uuid4(),
        consent_id=consent_id,
        case_id=case_id,
        action="consent_requested",
        consent_version=1,
        previous_status=None,
        new_status="pending",
        scopes_snapshot=_scopes_snapshot(scope_models),
        actor_type=actor.actor_type,
        actor_id=actor.actor_id,
        reason=(payload.coordinator_note or "").strip() or None,
    )

    activity = CaseActivity(
        case_id=case_id,
        event_type="consent_requested",
        actor_type=actor.actor_type,
        actor_id=actor.actor_id,
        event_metadata={
            "consent_id": str(consent_id),
            "consent_status": "pending",
            "requested_scopes_count": len(scope_models),
        },
    )

    try:
        session.add(consent)
        for sc_model in scope_models:
            session.add(sc_model)
        session.add(audit_entry)
        session.add(activity)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(
            code="invalid_input",
            message="Duplicate department and category in requested consent scopes.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        ) from exc
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist consent request.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    res = await session.execute(
        select(Consent)
        .where(Consent.id == consent_id)
        .options(selectinload(Consent.scopes))
    )
    return _serialize_consent(res.scalar_one())


async def record_student_consent(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    payload: ConsentCreateRequest,
) -> ConsentResponse:
    await _load_approved_case(session, case_id)

    if payload.consent_status == "denied" and any(sc.is_granted for sc in payload.scopes):
        raise AppError(
            code="invalid_input",
            message="Denied consent cannot mark individual scopes as granted.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    now = datetime.now(UTC)
    granted_at = (
        now if payload.consent_status in {"granted", "partially_granted"} else None
    )

    consent_id = uuid.uuid4()
    consent = Consent(
        id=consent_id,
        case_id=case_id,
        consent_status=payload.consent_status,
        granted_at=granted_at,
        expires_at=payload.expires_at,
        revoked_at=now if payload.consent_status == "revoked" else None,
        consent_version=1,
        consent_source=payload.consent_source.strip(),
        recorded_by=actor.actor_id,
    )

    scope_models = [
        ConsentScope(
            id=uuid.uuid4(),
            consent_id=consent_id,
            department_code=sc.department_code.strip().lower(),
            information_category=sc.information_category,
            permitted_purposes=sc.permitted_purposes,
            is_granted=sc.is_granted,
        )
        for sc in payload.scopes
    ]

    audit_entry = ConsentAuditHistory(
        id=uuid.uuid4(),
        consent_id=consent_id,
        case_id=case_id,
        action="consent_recorded",
        consent_version=1,
        previous_status=None,
        new_status=payload.consent_status,
        scopes_snapshot=_scopes_snapshot(payload.scopes),
        actor_type=actor.actor_type,
        actor_id=actor.actor_id,
    )

    activity = CaseActivity(
        case_id=case_id,
        event_type="consent_recorded",
        actor_type=actor.actor_type,
        actor_id=actor.actor_id,
        event_metadata={
            "consent_id": str(consent_id),
            "consent_status": payload.consent_status,
            "consent_version": 1,
            "scopes_count": len(scope_models),
        },
    )

    try:
        session.add(consent)
        for sc_model in scope_models:
            session.add(sc_model)
        session.add(audit_entry)
        session.add(activity)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(
            code="invalid_input",
            message="Duplicate department and category in consent scopes.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        ) from exc
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist student consent.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    res = await session.execute(
        select(Consent)
        .where(Consent.id == consent_id)
        .options(selectinload(Consent.scopes))
    )
    saved = res.scalar_one()
    return _serialize_consent(saved)


async def update_student_consent_scope(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    consent_id: uuid.UUID,
    actor: AuthenticatedActor,
    payload: ConsentScopeUpdateRequest,
) -> ConsentResponse:
    await _load_approved_case(session, case_id)

    try:
        res = await session.execute(
            select(Consent)
            .where(Consent.id == consent_id, Consent.case_id == case_id)
            .options(selectinload(Consent.scopes))
        )
        consent = res.scalar_one_or_none()
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load consent record.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if consent is None:
        raise AppError(
            code="consent_not_found",
            message=f"Consent '{consent_id}' was not found for case '{case_id}'.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if consent.consent_status == "revoked" or consent.revoked_at is not None:
        raise AppError(
            code="invalid_case_state",
            message="Revoked consent cannot be re-enabled; record a new explicit consent instead.",
            status_code=status.HTTP_409_CONFLICT,
        )

    previous_status = consent.consent_status
    next_status = payload.consent_status or consent.consent_status
    if next_status == "denied" and any(sc.is_granted for sc in payload.scopes):
        raise AppError(
            code="invalid_input",
            message="Denied consent cannot mark individual scopes as granted.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    next_version = consent.consent_version + 1
    now = datetime.now(UTC)

    consent.consent_status = next_status
    consent.consent_version = next_version
    consent.updated_at = now
    if previous_status == "pending" and next_status in {
        "granted",
        "partially_granted",
        "denied",
    }:
        consent.consent_source = "student_authenticated_portal"
        consent.recorded_by = actor.actor_id
    if payload.expires_at is not None:
        consent.expires_at = payload.expires_at
    if next_status in {"granted", "partially_granted"} and consent.granted_at is None:
        consent.granted_at = now
    if next_status == "denied":
        consent.granted_at = None

    existing_by_key = {
        (sc.department_code, sc.information_category): sc for sc in consent.scopes
    }
    for sc_input in payload.scopes:
        key = (sc_input.department_code.strip().lower(), sc_input.information_category)
        existing = existing_by_key.get(key)
        if existing is not None:
            existing.permitted_purposes = sc_input.permitted_purposes
            existing.is_granted = sc_input.is_granted
            existing.updated_at = now
        else:
            session.add(
                ConsentScope(
                    id=uuid.uuid4(),
                    consent_id=consent.id,
                    department_code=key[0],
                    information_category=key[1],
                    permitted_purposes=sc_input.permitted_purposes,
                    is_granted=sc_input.is_granted,
                )
            )

    try:
        await session.flush()
        refreshed_scopes_res = await session.execute(
            select(ConsentScope).where(ConsentScope.consent_id == consent.id)
        )
        all_scopes = list(refreshed_scopes_res.scalars().all())

        session.add(
            ConsentAuditHistory(
                id=uuid.uuid4(),
                consent_id=consent.id,
                case_id=case_id,
                action="consent_updated",
                consent_version=next_version,
                previous_status=previous_status,
                new_status=next_status,
                scopes_snapshot=_scopes_snapshot(all_scopes),
                actor_type=actor.actor_type,
                actor_id=actor.actor_id,
            )
        )
        session.add(
            CaseActivity(
                case_id=case_id,
                event_type="consent_updated",
                actor_type=actor.actor_type,
                actor_id=actor.actor_id,
                event_metadata={
                    "consent_id": str(consent.id),
                    "previous_status": previous_status,
                    "new_status": next_status,
                    "consent_version": next_version,
                },
            )
        )
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to update consent scopes.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    final_res = await session.execute(
        select(Consent)
        .where(Consent.id == consent.id)
        .options(selectinload(Consent.scopes))
    )
    return _serialize_consent(final_res.scalar_one())


async def revoke_student_consent(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    consent_id: uuid.UUID,
    actor: AuthenticatedActor,
    payload: ConsentRevokeRequest,
) -> ConsentResponse:
    await _load_approved_case(session, case_id)

    try:
        res = await session.execute(
            select(Consent)
            .where(Consent.id == consent_id, Consent.case_id == case_id)
            .options(selectinload(Consent.scopes))
        )
        consent = res.scalar_one_or_none()
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load consent record.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if consent is None:
        raise AppError(
            code="consent_not_found",
            message=f"Consent '{consent_id}' was not found for case '{case_id}'.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if consent.consent_status == "revoked" or consent.revoked_at is not None:
        raise AppError(
            code="invalid_case_state",
            message="Consent has already been revoked.",
            status_code=status.HTTP_409_CONFLICT,
        )

    previous_status = consent.consent_status
    next_version = consent.consent_version + 1
    now = datetime.now(UTC)

    consent.consent_status = "revoked"
    consent.revoked_at = now
    consent.revocation_reason = payload.reason.strip()
    consent.consent_version = next_version
    consent.updated_at = now

    session.add(
        ConsentAuditHistory(
            id=uuid.uuid4(),
            consent_id=consent.id,
            case_id=case_id,
            action="consent_revoked",
            consent_version=next_version,
            previous_status=previous_status,
            new_status="revoked",
            scopes_snapshot=_scopes_snapshot(consent.scopes),
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            reason=consent.revocation_reason,
        )
    )
    session.add(
        CaseActivity(
            case_id=case_id,
            event_type="consent_revoked",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={
                "consent_id": str(consent.id),
                "previous_status": previous_status,
                "consent_version": next_version,
            },
        )
    )

    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to revoke consent.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    final_res = await session.execute(
        select(Consent)
        .where(Consent.id == consent.id)
        .options(selectinload(Consent.scopes))
    )
    return _serialize_consent(final_res.scalar_one())


async def list_case_consents(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
) -> list[ConsentResponse]:
    try:
        case_res = await session.execute(select(Case.id).where(Case.id == case_id))
        if case_res.scalar_one_or_none() is None:
            raise AppError(
                code="case_not_found",
                message=f"Case '{case_id}' was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        res = await session.execute(
            select(Consent)
            .where(Consent.case_id == case_id)
            .options(selectinload(Consent.scopes))
            .order_by(Consent.created_at.desc())
        )
        consents = list(res.scalars().all())
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load case consents.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return [_serialize_consent(c) for c in consents]


async def list_consent_history(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
) -> list[ConsentAuditHistoryResponse]:
    try:
        case_res = await session.execute(select(Case.id).where(Case.id == case_id))
        if case_res.scalar_one_or_none() is None:
            raise AppError(
                code="case_not_found",
                message=f"Case '{case_id}' was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        res = await session.execute(
            select(ConsentAuditHistory)
            .where(ConsentAuditHistory.case_id == case_id)
            .order_by(ConsentAuditHistory.created_at.asc())
        )
        entries = list(res.scalars().all())
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load consent audit history.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return [_serialize_audit(e) for e in entries]


# --- Sharing Plans & Policy Evaluation ---


async def create_sharing_plan(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    payload: SharingPlanCreateRequest,
) -> SharingPlanResponse:
    case = await _load_approved_case(session, case_id)

    dept_ids = [req.department_id for req in payload.requests]
    if len(set(dept_ids)) != len(dept_ids):
        raise AppError(
            code="invalid_input",
            message="Each department may appear at most once in a sharing plan request.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    try:
        depts_res = await session.execute(
            select(Department)
            .where(Department.id.in_(dept_ids))
            .options(selectinload(Department.access_rules))
        )
        departments = {d.id: d for d in depts_res.scalars().all()}

        consent_res = await session.execute(
            select(Consent)
            .where(Consent.case_id == case_id)
            .options(selectinload(Consent.scopes))
            .order_by(Consent.created_at.desc())
            .limit(1)
        )
        latest_consent = consent_res.scalar_one_or_none()

        policies_res = await session.execute(
            select(InstitutionalPolicy).where(InstitutionalPolicy.is_active.is_(True))
        )
        active_policies = [
            PolicyRuleInput(
                policy_version=p.policy_version,
                information_category=p.information_category,
                department_code=p.department_code,
                purpose=p.purpose,
                effect=p.effect,
                reason=p.reason,
                is_active=p.is_active,
            )
            for p in policies_res.scalars().all()
        ]
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load data required for policy evaluation.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    missing_depts = [str(did) for did in dept_ids if did not in departments]
    if missing_depts:
        raise AppError(
            code="department_not_found",
            message=f"Unknown department ID(s): {', '.join(missing_depts)}.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    consent_input: ConsentInputData | None = None
    if latest_consent is not None:
        consent_input = ConsentInputData(
            id=str(latest_consent.id),
            consent_status=latest_consent.consent_status,
            granted_at=latest_consent.granted_at,
            expires_at=latest_consent.expires_at,
            revoked_at=latest_consent.revoked_at,
            scopes=[
                ConsentScopeInputData(
                    department_code=sc.department_code,
                    information_category=sc.information_category,
                    permitted_purposes=list(sc.permitted_purposes or []),
                    is_granted=sc.is_granted,
                )
                for sc in latest_consent.scopes
            ],
        )

    verified_categories = extract_verified_case_categories(
        case_status=case.status,
        extracted_data=case.extracted_data,
        reviewed_data=case.reviewed_data,
    )

    now = datetime.now(UTC)
    plan_id = uuid.uuid4()
    plan_items: list[SharingPlanItem] = []
    dept_activities: list[CaseActivity] = []
    plan_blocked_reasons: list[str] = []

    for req in payload.requests:
        dept = departments[req.department_id]
        access_rules = [
            AccessRuleInput(
                role=r.role,
                information_category=r.information_category,
                permitted_purposes=list(r.permitted_purposes or []),
                is_active=r.is_active,
            )
            for r in dept.access_rules
        ]
        decision = evaluate_department_sharing(
            case_status=case.status,
            verified_case_categories=verified_categories,
            consent=consent_input,
            department_code=dept.department_code,
            department_active=dept.is_active,
            access_rules=access_rules,
            requested_purpose=req.requested_purpose,
            requested_categories=req.requested_categories,
            institutional_policies=active_policies,
            policy_version=settings.consent_policy_version,
            evaluated_at=now,
        )

        # Coordinator referral framing notes are only attached when department has authorization
        scoped_note = (
            req.coordinator_note.strip()
            if req.coordinator_note
            and decision.authorization_status in {"authorized", "partially_authorized"}
            else None
        )

        plan_items.append(
            SharingPlanItem(
                id=uuid.uuid4(),
                sharing_plan_id=plan_id,
                department_id=dept.id,
                authorization_status=decision.authorization_status,
                requested_purpose=req.requested_purpose,
                requested_categories=list(req.requested_categories),
                permitted_categories=list(decision.allowed_categories),
                filtered_payload=decision.filtered_payload,
                excluded_categories=[
                    ex.model_dump(mode="json") for ex in decision.excluded_categories
                ],
                blocked_reasons=decision.blocked_reasons,
                coordinator_note=scoped_note,
            )
        )

        plan_blocked_reasons.extend(decision.blocked_reasons)

        event_type_map = {
            "authorized": "department_authorized",
            "partially_authorized": "department_partially_authorized",
            "blocked": "department_blocked",
            "awaiting_consent": "consent_missing",
        }
        dept_activities.append(
            CaseActivity(
                case_id=case_id,
                event_type=event_type_map[decision.authorization_status],
                actor_type=actor.actor_type,
                actor_id=actor.actor_id,
                event_metadata={
                    "sharing_plan_id": str(plan_id),
                    "department_code": dept.department_code,
                    "purpose": req.requested_purpose,
                    "policy_version": decision.policy_version,
                    "decision_outcome": decision.authorization_status,
                    "permitted_count": len(decision.allowed_categories),
                    "excluded_count": len(decision.excluded_categories),
                },
            )
        )

    overall_status = compute_overall_plan_status(
        [it.authorization_status for it in plan_items]  # type: ignore[arg-type]
    )

    sharing_plan = SharingPlan(
        id=plan_id,
        case_id=case_id,
        consent_id=latest_consent.id if latest_consent else None,
        plan_status=overall_status,
        policy_version=settings.consent_policy_version,
        generated_at=now,
        created_by=actor.actor_id,
        blocked_reasons=sorted(set(plan_blocked_reasons)),
    )

    plan_activity = CaseActivity(
        case_id=case_id,
        event_type="sharing_plan_created",
        actor_type=actor.actor_type,
        actor_id=actor.actor_id,
        event_metadata={
            "sharing_plan_id": str(plan_id),
            "plan_status": overall_status,
            "policy_version": settings.consent_policy_version,
            "departments_count": len(plan_items),
        },
    )
    eval_activity = CaseActivity(
        case_id=case_id,
        event_type="policy_evaluation_completed",
        actor_type="policy_engine",
        actor_id=settings.consent_policy_version,
        event_metadata={
            "sharing_plan_id": str(plan_id),
            "plan_status": overall_status,
            "policy_version": settings.consent_policy_version,
        },
    )

    try:
        session.add(sharing_plan)
        for item in plan_items:
            session.add(item)
        session.add(plan_activity)
        for d_act in dept_activities:
            session.add(d_act)
        session.add(eval_activity)
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist sharing plan.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return await get_sharing_plan_by_id(session=session, plan_id=plan_id)


async def list_case_sharing_plans(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
) -> list[SharingPlanResponse]:
    try:
        case_res = await session.execute(select(Case.id).where(Case.id == case_id))
        if case_res.scalar_one_or_none() is None:
            raise AppError(
                code="case_not_found",
                message=f"Case '{case_id}' was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        res = await session.execute(
            select(SharingPlan)
            .where(SharingPlan.case_id == case_id)
            .options(
                selectinload(SharingPlan.items).selectinload(SharingPlanItem.department)
            )
            .order_by(SharingPlan.created_at.desc())
        )
        plans = list(res.scalars().all())
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load sharing plans.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    return [_serialize_plan(p) for p in plans]


async def get_sharing_plan_by_id(
    *,
    session: AsyncSession,
    plan_id: uuid.UUID,
) -> SharingPlanResponse:
    try:
        res = await session.execute(
            select(SharingPlan)
            .where(SharingPlan.id == plan_id)
            .options(
                selectinload(SharingPlan.items).selectinload(SharingPlanItem.department)
            )
        )
        plan = res.scalar_one_or_none()
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load sharing plan.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if plan is None:
        raise AppError(
            code="sharing_plan_not_found",
            message=f"Sharing plan '{plan_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return _serialize_plan(plan)


async def get_department_sharing_item(
    *,
    session: AsyncSession,
    plan_id: uuid.UUID,
    department_id: uuid.UUID,
    actor: AuthenticatedActor,
) -> SharingPlanItemResponse:
    try:
        res = await session.execute(
            select(SharingPlanItem)
            .where(
                SharingPlanItem.sharing_plan_id == plan_id,
                SharingPlanItem.department_id == department_id,
            )
            .options(selectinload(SharingPlanItem.department))
        )
        item = res.scalar_one_or_none()
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load department sharing item.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if item is None:
        raise AppError(
            code="sharing_plan_item_not_found",
            message=(
                f"No sharing plan item found for plan '{plan_id}' "
                f"and department '{department_id}'."
            ),
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if actor.role == "department_officer":
        dept_code = item.department.department_code if item.department else ""
        if not actor.department_code or actor.department_code != dept_code:
            raise AppError(
                code="department_access_denied",
                message="Department officers may only retrieve their own department's payload.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    return _serialize_plan_item(item)


async def update_department_plan_note(
    *,
    session: AsyncSession,
    plan_id: uuid.UUID,
    department_id: uuid.UUID,
    coordinator_note: str,
) -> SharingPlanItemResponse:
    try:
        res = await session.execute(
            select(SharingPlanItem)
            .where(
                SharingPlanItem.sharing_plan_id == plan_id,
                SharingPlanItem.department_id == department_id,
            )
            .options(selectinload(SharingPlanItem.department))
        )
        item = res.scalar_one_or_none()
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load department sharing item.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if item is None:
        raise AppError(
            code="sharing_plan_item_not_found",
            message="Department sharing plan item was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if item.authorization_status not in {"authorized", "partially_authorized"}:
        raise AppError(
            code="invalid_case_state",
            message=(
                "Cannot save a coordinator referral note for a department whose "
                "sharing status is blocked or awaiting consent."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    item.coordinator_note = coordinator_note.strip() or None
    try:
        await session.commit()
        await session.refresh(item)
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to save coordinator note.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    return _serialize_plan_item(item)


async def approve_sharing_plan(
    *,
    session: AsyncSession,
    plan_id: uuid.UUID,
    actor: AuthenticatedActor,
    approval_note: str | None = None,
) -> SharingPlanResponse:
    """Explicit coordinator/admin approval of an eligible sharing plan."""
    try:
        res = await session.execute(
            select(SharingPlan)
            .where(SharingPlan.id == plan_id)
            .options(
                selectinload(SharingPlan.items).selectinload(SharingPlanItem.department)
            )
        )
        plan = res.scalar_one_or_none()
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load sharing plan for approval.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if plan is None:
        raise AppError(
            code="sharing_plan_not_found",
            message=f"Sharing plan '{plan_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    await _load_approved_case(session, plan.case_id)

    if plan.plan_status not in {"fully_authorized", "partially_authorized"}:
        raise AppError(
            code="invalid_case_state",
            message=(
                f"Sharing plan in status '{plan.plan_status}' cannot be approved. "
                "Obtain valid student consent and re-evaluate the sharing plan first."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    has_permitted_item = any(
        item.authorization_status in {"authorized", "partially_authorized"}
        for item in plan.items
    )
    if not has_permitted_item:
        raise AppError(
            code="invalid_case_state",
            message=(
                "Sharing plan has no authorized or partially authorized departments "
                "and cannot be approved."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )

    if plan.consent_id is not None:
        consent_res = await session.execute(
            select(Consent).where(Consent.id == plan.consent_id)
        )
        consent = consent_res.scalar_one_or_none()
        now_check = datetime.now(UTC)
        is_expired = False
        if consent and consent.expires_at is not None:
            exp_utc = (
                consent.expires_at.replace(tzinfo=UTC)
                if consent.expires_at.tzinfo is None
                else consent.expires_at.astimezone(UTC)
            )
            is_expired = exp_utc <= now_check
        if (
            consent is None
            or consent.consent_status not in {"granted", "partially_granted"}
            or consent.revoked_at is not None
            or is_expired
        ):
            raise AppError(
                code="invalid_case_state",
                message=(
                    "Underlying student consent is no longer valid (revoked, denied, "
                    "or expired). Re-evaluate the sharing plan before approving."
                ),
                status_code=status.HTTP_409_CONFLICT,
            )

    now = datetime.now(UTC)
    plan.approved_at = now
    plan.approved_by = actor.actor_id
    plan.approval_note = (approval_note or "").strip() or None
    plan.updated_at = now

    session.add(
        CaseActivity(
            case_id=plan.case_id,
            event_type="sharing_plan_approved",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={
                "sharing_plan_id": str(plan.id),
                "plan_status": plan.plan_status,
                "policy_version": plan.policy_version,
            },
        )
    )

    try:
        await session.commit()
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist sharing plan approval.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return await get_sharing_plan_by_id(session=session, plan_id=plan.id)
