from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator

from app.schemas.intake import StrictBaseModel

InformationCategory = Literal[
    "identity",
    "contact_information",
    "attendance",
    "financial_information",
    "academic_information",
    "support_requirements",
    "relevant_evidence",
]

ConsentStatusType = Literal[
    "granted",
    "partially_granted",
    "pending",
    "denied",
    "revoked",
    "expired",
    "incomplete",
]

DocumentVerificationStateType = Literal[
    "not_provided",
    "uploaded",
    "verification_required",
    "approved",
    "rejected",
]

SharingPlanStatusType = Literal[
    "fully_authorized",
    "partially_authorized",
    "blocked",
    "awaiting_consent",
]

SharingItemStatusType = Literal[
    "authorized",
    "partially_authorized",
    "blocked",
    "awaiting_consent",
]


class DepartmentCreate(StrictBaseModel):
    department_code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    department_name: str = Field(min_length=2, max_length=128)
    description: str = Field(min_length=2, max_length=1000)
    is_active: bool = True


class DepartmentUpdate(StrictBaseModel):
    department_name: str | None = Field(default=None, min_length=2, max_length=128)
    description: str | None = Field(default=None, min_length=2, max_length=1000)
    is_active: bool | None = None


class DepartmentAccessRuleCreate(StrictBaseModel):
    role: Literal["department_officer", "coordinator", "administrator"] = "department_officer"
    information_category: InformationCategory
    permitted_purposes: list[str] = Field(min_length=1, max_length=20)
    is_active: bool = True

    @field_validator("permitted_purposes")
    @classmethod
    def normalize_purposes(cls, values: list[str]) -> list[str]:
        cleaned = [v.strip().lower() for v in values if v.strip()]
        if not cleaned:
            raise ValueError("permitted_purposes must contain at least one non-empty purpose.")
        return sorted(set(cleaned))


class DepartmentAccessRuleResponse(StrictBaseModel):
    id: uuid.UUID
    department_id: uuid.UUID
    role: str
    information_category: InformationCategory
    permitted_purposes: list[str]
    is_active: bool
    created_at: datetime


class DepartmentResponse(StrictBaseModel):
    id: uuid.UUID
    department_code: str
    department_name: str
    description: str
    is_active: bool
    access_rules: list[DepartmentAccessRuleResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class InstitutionalPolicyCreate(StrictBaseModel):
    policy_version: str = Field(default="consent-policy-v1.0.0", min_length=2, max_length=64)
    information_category: InformationCategory
    department_code: str | None = Field(default=None, min_length=2, max_length=64)
    purpose: str | None = Field(default=None, min_length=2, max_length=128)
    effect: Literal["allow", "deny"]
    reason: str = Field(min_length=4, max_length=500)
    is_active: bool = True


class InstitutionalPolicyResponse(StrictBaseModel):
    id: uuid.UUID
    policy_version: str
    information_category: InformationCategory
    department_code: str | None
    purpose: str | None
    effect: Literal["allow", "deny"]
    reason: str
    is_active: bool
    created_by: str
    created_at: datetime


class ConsentScopeInput(StrictBaseModel):
    department_code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    information_category: InformationCategory
    permitted_purposes: list[str] = Field(min_length=1, max_length=20)
    is_granted: bool

    @field_validator("permitted_purposes")
    @classmethod
    def normalize_purposes(cls, values: list[str]) -> list[str]:
        cleaned = [v.strip().lower() for v in values if v.strip()]
        if not cleaned:
            raise ValueError("permitted_purposes must contain at least one non-empty purpose.")
        return sorted(set(cleaned))


class ConsentCreateRequest(StrictBaseModel):
    consent_status: ConsentStatusType
    consent_source: str = Field(
        default="student_authenticated_portal",
        min_length=2,
        max_length=64,
    )
    expires_at: datetime | None = None
    scopes: list[ConsentScopeInput] = Field(default_factory=list)


class ConsentScopeUpdateRequest(StrictBaseModel):
    consent_status: ConsentStatusType | None = None
    expires_at: datetime | None = None
    scopes: list[ConsentScopeInput] = Field(min_length=1)


class ConsentRequestCreate(StrictBaseModel):
    """Coordinator-initiated request for explicit student consent (always pending)."""

    expires_at: datetime | None = None
    coordinator_note: str | None = Field(default=None, max_length=500)
    requested_scopes: list[ConsentScopeInput] = Field(min_length=1, max_length=50)


class ConsentRevokeRequest(StrictBaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ConsentScopeResponse(StrictBaseModel):
    id: uuid.UUID
    consent_id: uuid.UUID
    department_code: str
    information_category: InformationCategory
    permitted_purposes: list[str]
    is_granted: bool
    created_at: datetime
    updated_at: datetime


class ConsentResponse(StrictBaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    consent_status: ConsentStatusType
    granted_at: datetime | None
    expires_at: datetime | None
    revoked_at: datetime | None
    revocation_reason: str | None
    consent_version: int
    consent_source: str
    recorded_by: str
    scopes: list[ConsentScopeResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ConsentAuditHistoryResponse(StrictBaseModel):
    id: uuid.UUID
    consent_id: uuid.UUID
    case_id: uuid.UUID
    action: str
    consent_version: int
    previous_status: str | None
    new_status: str
    scopes_snapshot: list[dict[str, Any]]
    actor_type: str
    actor_id: str
    reason: str | None
    created_at: datetime


class DepartmentSharingRequest(StrictBaseModel):
    department_id: uuid.UUID
    requested_purpose: str = Field(min_length=2, max_length=128)
    requested_categories: list[InformationCategory] = Field(min_length=1, max_length=10)
    coordinator_note: str | None = Field(default=None, max_length=1000)

    @field_validator("requested_purpose")
    @classmethod
    def normalize_purpose(cls, value: str) -> str:
        trimmed = value.strip().lower()
        if not trimmed:
            raise ValueError("requested_purpose must not be blank.")
        return trimmed


class SharingPlanCreateRequest(StrictBaseModel):
    requests: list[DepartmentSharingRequest] = Field(min_length=1, max_length=20)


class ExcludedCategoryInfo(StrictBaseModel):
    category: InformationCategory
    reason: str


class SharingPlanItemResponse(StrictBaseModel):
    id: uuid.UUID
    sharing_plan_id: uuid.UUID
    department_id: uuid.UUID
    department_code: str
    department_name: str
    authorization_status: SharingItemStatusType
    requested_purpose: str
    requested_categories: list[InformationCategory]
    permitted_categories: list[InformationCategory]
    filtered_payload: dict[str, Any]
    excluded_categories: list[ExcludedCategoryInfo]
    blocked_reasons: list[str]
    coordinator_note: str | None = None
    created_at: datetime


class SharingPlanResponse(StrictBaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    consent_id: uuid.UUID | None
    plan_status: SharingPlanStatusType
    policy_version: str
    generated_at: datetime
    created_by: str
    blocked_reasons: list[str]
    approved_at: datetime | None = None
    approved_by: str | None = None
    approval_note: str | None = None
    items: list[SharingPlanItemResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class SharingPlanNoteUpdateRequest(StrictBaseModel):
    coordinator_note: str = Field(max_length=1000)


class SharingPlanApproveRequest(StrictBaseModel):
    approval_note: str | None = Field(default=None, max_length=1000)


class CaseDocumentRequestCreate(StrictBaseModel):
    title: str = Field(min_length=2, max_length=200)
    required_for_departments: list[str] = Field(default_factory=list, max_length=20)
    verification_note: str | None = Field(default=None, max_length=500)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) < 2:
            raise ValueError("Document title must be at least 2 characters.")
        return trimmed

    @field_validator("required_for_departments")
    @classmethod
    def normalize_depts(cls, values: list[str]) -> list[str]:
        return sorted({v.strip().lower() for v in values if v.strip()})


class CaseDocumentVerifyRequest(StrictBaseModel):
    verification_state: Literal["approved", "rejected", "verification_required"]
    verification_note: str | None = Field(default=None, max_length=500)


class CaseDocumentResponse(StrictBaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    title: str
    file_name: str | None
    content_type: str | None
    size_bytes: int | None
    sha256_hash: str | None
    required_for_departments: list[str] = Field(default_factory=list)
    verification_state: DocumentVerificationStateType
    verification_note: str | None = None
    requested_by: str | None = None
    uploaded_by: str | None = None
    verified_by: str | None = None
    verified_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
