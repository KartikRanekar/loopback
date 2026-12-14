from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

CONSENT_STATUS_VALUES = (
    "granted",
    "partially_granted",
    "pending",
    "denied",
    "revoked",
    "expired",
    "incomplete",
)

DOCUMENT_VERIFICATION_STATES = (
    "not_provided",
    "uploaded",
    "verification_required",
    "approved",
    "rejected",
)

INFORMATION_CATEGORIES = (
    "identity",
    "contact_information",
    "attendance",
    "financial_information",
    "academic_information",
    "support_requirements",
    "relevant_evidence",
)

SHARING_PLAN_STATUS_VALUES = (
    "fully_authorized",
    "partially_authorized",
    "blocked",
    "awaiting_consent",
)

SHARING_ITEM_STATUS_VALUES = (
    "authorized",
    "partially_authorized",
    "blocked",
    "awaiting_consent",
)


class Department(Base):
    """Institutional university department configuration."""

    __tablename__ = "departments"
    __table_args__ = (
        Index("ix_departments_active", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    department_code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    department_name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    access_rules: Mapped[list[DepartmentAccessRule]] = relationship(
        back_populates="department",
        cascade="all, delete-orphan",
    )


class DepartmentAccessRule(Base):
    """RBAC access rules defining which roles may access which categories and purposes."""

    __tablename__ = "department_access_rules"
    __table_args__ = (
        UniqueConstraint(
            "department_id",
            "role",
            "information_category",
            name="uq_department_access_rules_dept_role_cat",
        ),
        Index("ix_department_access_rules_dept_active", "department_id", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(48), nullable=False)
    information_category: Mapped[str] = mapped_column(String(64), nullable=False)
    permitted_purposes: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    department: Mapped[Department] = relationship(back_populates="access_rules")


class InstitutionalPolicy(Base):
    """Configurable institutional privacy rules evaluated deterministically."""

    __tablename__ = "institutional_policies"
    __table_args__ = (
        CheckConstraint(
            "effect IN ('allow', 'deny')",
            name="ck_institutional_policies_effect",
        ),
        Index("ix_institutional_policies_active_cat", "is_active", "information_category"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    information_category: Mapped[str] = mapped_column(String(64), nullable=False)
    department_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    purpose: Mapped[str | None] = mapped_column(String(128), nullable=True)
    effect: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Consent(Base):
    """Explicit student consent record tied to an approved case."""

    __tablename__ = "consents"
    __table_args__ = (
        CheckConstraint(
            "consent_status IN ('granted', 'partially_granted', 'pending', "
            "'denied', 'revoked', 'expired', 'incomplete')",
            name="ck_consents_status",
        ),
        Index("ix_consents_case_created", "case_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cases.id", ondelete="CASCADE"),
        nullable=False,
    )
    consent_status: Mapped[str] = mapped_column(String(32), nullable=False)
    granted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revocation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    consent_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    consent_source: Mapped[str] = mapped_column(String(64), nullable=False)
    recorded_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    scopes: Mapped[list[ConsentScope]] = relationship(
        back_populates="consent",
        cascade="all, delete-orphan",
        order_by="ConsentScope.department_code.asc(), ConsentScope.information_category.asc()",
    )
    audit_entries: Mapped[list[ConsentAuditHistory]] = relationship(
        back_populates="consent",
        cascade="all, delete-orphan",
        order_by="ConsentAuditHistory.created_at.asc()",
    )


class ConsentScope(Base):
    """Granular permission per department, information category, and purpose."""

    __tablename__ = "consent_scopes"
    __table_args__ = (
        UniqueConstraint(
            "consent_id",
            "department_code",
            "information_category",
            name="uq_consent_scopes_consent_dept_cat",
        ),
        Index("ix_consent_scopes_consent_dept", "consent_id", "department_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    consent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("consents.id", ondelete="CASCADE"),
        nullable=False,
    )
    department_code: Mapped[str] = mapped_column(String(64), nullable=False)
    information_category: Mapped[str] = mapped_column(String(64), nullable=False)
    permitted_purposes: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    is_granted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    consent: Mapped[Consent] = relationship(back_populates="scopes")


class ConsentAuditHistory(Base):
    """Immutable historical record of every consent grant, update, and revocation."""

    __tablename__ = "consent_audit_history"
    __table_args__ = (
        Index("ix_consent_audit_history_case_created", "case_id", "created_at"),
        Index("ix_consent_audit_history_consent_created", "consent_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    consent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("consents.id", ondelete="CASCADE"),
        nullable=False,
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cases.id", ondelete="CASCADE"),
        nullable=False,
    )
    action: Mapped[str] = mapped_column(String(48), nullable=False)
    consent_version: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    scopes_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    actor_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    consent: Mapped[Consent] = relationship(back_populates="audit_entries")


class SharingPlan(Base):
    """Persisted deterministic policy-engine sharing evaluation for an approved case."""

    __tablename__ = "sharing_plans"
    __table_args__ = (
        CheckConstraint(
            "plan_status IN ('fully_authorized', 'partially_authorized', "
            "'blocked', 'awaiting_consent')",
            name="ck_sharing_plans_status",
        ),
        Index("ix_sharing_plans_case_created", "case_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cases.id", ondelete="CASCADE"),
        nullable=False,
    )
    consent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("consents.id", ondelete="SET NULL"),
        nullable=True,
    )
    plan_status: Mapped[str] = mapped_column(String(48), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    blocked_reasons: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    approved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    approval_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    items: Mapped[list[SharingPlanItem]] = relationship(
        back_populates="sharing_plan",
        cascade="all, delete-orphan",
        order_by="SharingPlanItem.created_at.asc()",
    )


class SharingPlanItem(Base):
    """Department-specific authorization decision and permission-filtered payload."""

    __tablename__ = "sharing_plan_items"
    __table_args__ = (
        CheckConstraint(
            "authorization_status IN ('authorized', 'partially_authorized', "
            "'blocked', 'awaiting_consent')",
            name="ck_sharing_plan_items_status",
        ),
        UniqueConstraint(
            "sharing_plan_id",
            "department_id",
            name="uq_sharing_plan_items_plan_dept",
        ),
        Index("ix_sharing_plan_items_plan", "sharing_plan_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    sharing_plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sharing_plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    authorization_status: Mapped[str] = mapped_column(String(48), nullable=False)
    requested_purpose: Mapped[str] = mapped_column(String(128), nullable=False)
    requested_categories: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    permitted_categories: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    filtered_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    excluded_categories: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    blocked_reasons: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    coordinator_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    sharing_plan: Mapped[SharingPlan] = relationship(back_populates="items")
    department: Mapped[Department] = relationship()


class CaseDocument(Base):
    """Supporting evidence document or request associated with a student case."""

    __tablename__ = "case_documents"
    __table_args__ = (
        CheckConstraint(
            "verification_state IN ('not_provided', 'uploaded', "
            "'verification_required', 'approved', 'rejected')",
            name="ck_case_documents_verification_state",
        ),
        Index("ix_case_documents_case_created", "case_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cases.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    storage_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sha256_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    required_for_departments: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    verification_state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="not_provided"
    )
    verification_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    uploaded_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    verified_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
