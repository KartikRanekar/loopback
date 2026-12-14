from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

CASE_STATUS_VALUES = (
    "extracted",
    "in_review",
    "awaiting_clarification",
    "approved_for_feature_02",
)

CLARIFICATION_STATUS_VALUES = (
    "recorded",
    "answered",
    "cancelled",
)


class Case(Base):
    """Primary student support intake case record."""

    __tablename__ = "cases"
    __table_args__ = (
        CheckConstraint(
            "status IN ('extracted', 'in_review', 'awaiting_clarification', "
            "'approved_for_feature_02')",
            name="ck_cases_status",
        ),
        CheckConstraint("char_length(trim(original_query)) > 0", name="ck_cases_non_empty_query"),
        Index("ix_cases_status", "status"),
        Index("ix_cases_created_at", "created_at"),
        Index("ix_cases_student_actor_id", "student_actor_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    original_query: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    reviewed_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(48), nullable=False, default="extracted")

    model_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)

    idempotency_key: Mapped[str | None] = mapped_column(
        String(128), nullable=True, unique=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    approved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)

    # Where the final summary is emailed, and which signed-in student owns the case.
    student_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    student_actor_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    activities: Mapped[list[CaseActivity]] = relationship(
        back_populates="case",
        cascade="all, delete-orphan",
        order_by="CaseActivity.created_at.asc()",
    )
    clarification_requests: Mapped[list[CaseClarificationRequest]] = relationship(
        back_populates="case",
        cascade="all, delete-orphan",
        order_by="CaseClarificationRequest.created_at.asc()",
    )


class CaseActivity(Base):
    """Audit trail of case lifecycle events (without duplicating raw student text)."""

    __tablename__ = "case_activities"
    __table_args__ = (
        Index("ix_case_activities_case_created", "case_id", "created_at"),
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
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    event_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    case: Mapped[Case] = relationship(back_populates="activities")


class CaseClarificationRequest(Base):
    """Persisted coordinator clarification requests (no email dispatch in Feature 01)."""

    __tablename__ = "case_clarification_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('recorded', 'answered', 'cancelled')",
            name="ck_case_clarification_requests_status",
        ),
        Index("ix_case_clarification_requests_case_created", "case_id", "created_at"),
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
    questions: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    coordinator_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="recorded",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    case: Mapped[Case] = relationship(back_populates="clarification_requests")


from app.db.models_consent import (  # noqa: E402, F401
    CaseDocument,
    Consent,
    ConsentAuditHistory,
    ConsentScope,
    Department,
    DepartmentAccessRule,
    InstitutionalPolicy,
    SharingPlan,
    SharingPlanItem,
)
from app.db.models_follow_through import (  # noqa: E402, F401
    AlternativeRoutingProposal,
    CaseOutcome,
    CommunicationRecord,
    DepartmentalHandoff,
)
from app.db.models_journey import (  # noqa: E402, F401
    JourneyAction,
    JourneyActionUpdate,
    JourneyEmailDelivery,
    JourneyOutcome,
    JourneyRoadmap,
    JourneySharingDepartment,
    JourneySharingPlan,
)
from app.db.models_routing import (  # noqa: E402, F401
    SupportPlan,
    SupportPlanTask,
)
