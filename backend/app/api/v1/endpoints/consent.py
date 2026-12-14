from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthenticatedActor, require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.schemas.consent import (
    CaseDocumentRequestCreate,
    CaseDocumentResponse,
    CaseDocumentVerifyRequest,
    ConsentAuditHistoryResponse,
    ConsentCreateRequest,
    ConsentRequestCreate,
    ConsentResponse,
    ConsentRevokeRequest,
    ConsentScopeUpdateRequest,
    DepartmentAccessRuleCreate,
    DepartmentAccessRuleResponse,
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
    InstitutionalPolicyCreate,
    InstitutionalPolicyResponse,
    SharingPlanApproveRequest,
    SharingPlanCreateRequest,
    SharingPlanItemResponse,
    SharingPlanNoteUpdateRequest,
    SharingPlanResponse,
)
from app.services.consent_workflow import (
    approve_sharing_plan,
    create_department,
    create_institutional_policy,
    create_sharing_plan,
    get_department_sharing_item,
    get_sharing_plan_by_id,
    list_case_consents,
    list_case_sharing_plans,
    list_consent_history,
    list_departments,
    list_institutional_policies,
    record_student_consent,
    request_student_consent,
    revoke_student_consent,
    update_department,
    update_department_plan_note,
    update_student_consent_scope,
    upsert_department_access_rule,
)
from app.services.document_workflow import (
    create_case_document_request,
    list_case_documents,
    upload_case_document,
    verify_case_document,
)

router = APIRouter(tags=["consent-sharing"])


# --- Departments, RBAC Rules & Institutional Policies ---


@router.get(
    "/departments",
    response_model=list[DepartmentResponse],
    summary="List configured institutional departments and RBAC access rules",
)
async def get_departments(
    _: AuthenticatedActor = Depends(
        require_roles("student", "coordinator", "department_officer", "administrator")
    ),
    session: AsyncSession = Depends(get_db_session),
) -> list[DepartmentResponse]:
    return await list_departments(session)


@router.post(
    "/departments",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an institutional department (administrator only)",
)
async def post_department(
    payload: DepartmentCreate,
    _: AuthenticatedActor = Depends(require_roles("administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> DepartmentResponse:
    return await create_department(session=session, payload=payload)


@router.patch(
    "/departments/{department_id}",
    response_model=DepartmentResponse,
    summary="Update or deactivate an institutional department (administrator only)",
)
async def patch_department(
    department_id: uuid.UUID,
    payload: DepartmentUpdate,
    _: AuthenticatedActor = Depends(require_roles("administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> DepartmentResponse:
    return await update_department(
        session=session,
        department_id=department_id,
        payload=payload,
    )


@router.post(
    "/departments/{department_id}/access-rules",
    response_model=DepartmentAccessRuleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create or update a department RBAC access rule (administrator only)",
)
async def post_department_access_rule(
    department_id: uuid.UUID,
    payload: DepartmentAccessRuleCreate,
    _: AuthenticatedActor = Depends(require_roles("administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> DepartmentAccessRuleResponse:
    return await upsert_department_access_rule(
        session=session,
        department_id=department_id,
        payload=payload,
    )


@router.get(
    "/policies",
    response_model=list[InstitutionalPolicyResponse],
    summary="List institutional privacy policy rules",
)
async def get_policies(
    _: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> list[InstitutionalPolicyResponse]:
    return await list_institutional_policies(session)


@router.post(
    "/policies",
    response_model=InstitutionalPolicyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an institutional privacy policy rule (administrator only)",
)
async def post_policy(
    payload: InstitutionalPolicyCreate,
    actor: AuthenticatedActor = Depends(require_roles("administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> InstitutionalPolicyResponse:
    return await create_institutional_policy(
        session=session,
        actor=actor,
        payload=payload,
    )


# --- Student Consents & Audit History ---


@router.post(
    "/cases/{case_id}/consent-requests",
    response_model=ConsentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Request explicit student consent (creates pending record, never grants consent)",
)
async def post_case_consent_request(
    case_id: uuid.UUID,
    payload: ConsentRequestCreate,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> ConsentResponse:
    return await request_student_consent(
        session=session,
        case_id=case_id,
        actor=actor,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/consents",
    response_model=ConsentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record explicit student consent scopes (student role required)",
)
async def post_case_consent(
    case_id: uuid.UUID,
    payload: ConsentCreateRequest,
    actor: AuthenticatedActor = Depends(require_roles("student")),
    session: AsyncSession = Depends(get_db_session),
) -> ConsentResponse:
    return await record_student_consent(
        session=session,
        case_id=case_id,
        actor=actor,
        payload=payload,
    )


@router.patch(
    "/cases/{case_id}/consents/{consent_id}",
    response_model=ConsentResponse,
    summary="Update student consent scopes (student role required)",
)
async def patch_case_consent(
    case_id: uuid.UUID,
    consent_id: uuid.UUID,
    payload: ConsentScopeUpdateRequest,
    actor: AuthenticatedActor = Depends(require_roles("student")),
    session: AsyncSession = Depends(get_db_session),
) -> ConsentResponse:
    return await update_student_consent_scope(
        session=session,
        case_id=case_id,
        consent_id=consent_id,
        actor=actor,
        payload=payload,
    )


@router.get(
    "/cases/{case_id}/consents",
    response_model=list[ConsentResponse],
    summary="Retrieve student consent records for a case",
)
async def get_case_consents(
    case_id: uuid.UUID,
    _: AuthenticatedActor = Depends(
        require_roles("student", "coordinator", "administrator")
    ),
    session: AsyncSession = Depends(get_db_session),
) -> list[ConsentResponse]:
    return await list_case_consents(session=session, case_id=case_id)


@router.post(
    "/cases/{case_id}/consents/{consent_id}/revoke",
    response_model=ConsentResponse,
    summary="Revoke student consent immediately (student role required)",
)
async def post_revoke_consent(
    case_id: uuid.UUID,
    consent_id: uuid.UUID,
    payload: ConsentRevokeRequest,
    actor: AuthenticatedActor = Depends(require_roles("student")),
    session: AsyncSession = Depends(get_db_session),
) -> ConsentResponse:
    return await revoke_student_consent(
        session=session,
        case_id=case_id,
        consent_id=consent_id,
        actor=actor,
        payload=payload,
    )


@router.get(
    "/cases/{case_id}/consent-history",
    response_model=list[ConsentAuditHistoryResponse],
    summary="Retrieve immutable consent audit history for a case",
)
async def get_case_consent_history(
    case_id: uuid.UUID,
    _: AuthenticatedActor = Depends(
        require_roles("student", "coordinator", "administrator")
    ),
    session: AsyncSession = Depends(get_db_session),
) -> list[ConsentAuditHistoryResponse]:
    return await list_consent_history(session=session, case_id=case_id)


# --- Deterministic Sharing Plans ---


@router.post(
    "/cases/{case_id}/sharing-plans",
    response_model=SharingPlanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Evaluate and persist a permission-validated sharing plan",
)
async def post_sharing_plan(
    case_id: uuid.UUID,
    payload: SharingPlanCreateRequest,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> SharingPlanResponse:
    return await create_sharing_plan(
        session=session,
        case_id=case_id,
        actor=actor,
        settings=settings,
        payload=payload,
    )


@router.get(
    "/cases/{case_id}/sharing-plans",
    response_model=list[SharingPlanResponse],
    summary="List sharing plans for a case",
)
async def get_case_sharing_plans(
    case_id: uuid.UUID,
    _: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> list[SharingPlanResponse]:
    return await list_case_sharing_plans(session=session, case_id=case_id)


@router.get(
    "/sharing-plans/{plan_id}",
    response_model=SharingPlanResponse,
    summary="Retrieve a specific sharing plan",
)
async def get_sharing_plan(
    plan_id: uuid.UUID,
    _: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> SharingPlanResponse:
    return await get_sharing_plan_by_id(session=session, plan_id=plan_id)


@router.get(
    "/sharing-plans/{plan_id}/departments/{department_id}",
    response_model=SharingPlanItemResponse,
    summary="Retrieve a single department's filtered payload (enforces department isolation)",
)
async def get_sharing_plan_department_payload(
    plan_id: uuid.UUID,
    department_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(
        require_roles("coordinator", "administrator", "department_officer")
    ),
    session: AsyncSession = Depends(get_db_session),
) -> SharingPlanItemResponse:
    return await get_department_sharing_item(
        session=session,
        plan_id=plan_id,
        department_id=department_id,
        actor=actor,
    )


@router.patch(
    "/sharing-plans/{plan_id}/departments/{department_id}/note",
    response_model=SharingPlanItemResponse,
    summary="Save a coordinator referral framing note within permission scope",
)
async def patch_sharing_plan_department_note(
    plan_id: uuid.UUID,
    department_id: uuid.UUID,
    payload: SharingPlanNoteUpdateRequest,
    _: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> SharingPlanItemResponse:
    return await update_department_plan_note(
        session=session,
        plan_id=plan_id,
        department_id=department_id,
        coordinator_note=payload.coordinator_note,
    )


@router.post(
    "/sharing-plans/{plan_id}/approve",
    response_model=SharingPlanResponse,
    summary="Approve an authorized sharing plan for Feature 03 routing handoff",
)
async def post_approve_sharing_plan(
    plan_id: uuid.UUID,
    payload: SharingPlanApproveRequest | None = None,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> SharingPlanResponse:
    return await approve_sharing_plan(
        session=session,
        plan_id=plan_id,
        actor=actor,
        approval_note=payload.approval_note if payload else None,
    )


# --- Supporting Documents & Verification ---


@router.get(
    "/cases/{case_id}/documents",
    response_model=list[CaseDocumentResponse],
    summary="List supporting documents and requests for a case",
)
async def get_case_documents(
    case_id: uuid.UUID,
    _: AuthenticatedActor = Depends(
        require_roles("student", "coordinator", "administrator")
    ),
    session: AsyncSession = Depends(get_db_session),
) -> list[CaseDocumentResponse]:
    return await list_case_documents(session=session, case_id=case_id)


@router.post(
    "/cases/{case_id}/documents/requests",
    response_model=CaseDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a coordinator request for a supporting document",
)
async def post_case_document_request(
    case_id: uuid.UUID,
    payload: CaseDocumentRequestCreate,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> CaseDocumentResponse:
    return await create_case_document_request(
        session=session,
        case_id=case_id,
        actor=actor,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/documents",
    response_model=CaseDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a real supporting document file for a case",
)
async def post_case_document_upload(
    case_id: uuid.UUID,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    required_for_departments: str | None = Form(default=None),
    document_id: uuid.UUID | None = Form(default=None),
    actor: AuthenticatedActor = Depends(
        require_roles("student", "coordinator", "administrator")
    ),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> CaseDocumentResponse:
    depts = (
        [part.strip() for part in required_for_departments.split(",") if part.strip()]
        if required_for_departments
        else None
    )
    return await upload_case_document(
        session=session,
        case_id=case_id,
        actor=actor,
        settings=settings,
        file=file,
        title=title,
        required_for_departments=depts,
        document_id=document_id,
    )


@router.post(
    "/cases/{case_id}/documents/{document_id}/verify",
    response_model=CaseDocumentResponse,
    summary="Approve, reject, or flag an uploaded document (coordinator/administrator)",
)
async def post_verify_case_document(
    case_id: uuid.UUID,
    document_id: uuid.UUID,
    payload: CaseDocumentVerifyRequest,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
) -> CaseDocumentResponse:
    return await verify_case_document(
        session=session,
        case_id=case_id,
        document_id=document_id,
        actor=actor,
        payload=payload,
    )
