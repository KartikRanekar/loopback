from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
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
from app.db.models_consent import Department

HANDOFF_STATUS_VALUES = (
    "draft",
    "approved",
    "sent",
    "awaiting_acceptance",
    "accepted",
    "in_progress",
    "completed_pending_verification",
    "verified",
    "completed",
    "declined",
    "overdue",
    "escalated",
)

ALTERNATIVE_PROPOSAL_STATUS_VALUES = (
    "pending_review",
    "approved",
    "rejected",
)

COMMUNICATION_CATEGORY_VALUES = (
    "referral",
    "progress",
    "resolution_report",
)

CASE_OUTCOME_STATE_VALUES = (
    "open",
    "escalated_open",
    "resolved_pending_approval",
    "closed",
)


class DepartmentalHandoff(Base):
    """Persistent departmental referral and closed-loop tracking record."""

    __tablename__ = "departmental_handoffs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'approved', 'sent', 'awaiting_acceptance', "
            "'accepted', 'in_progress', 'completed_pending_verification', 'verified', "
            "'completed', 'declined', 'overdue', 'escalated')",
            name="ck_departmental_handoffs_status",
        ),
        Index("ix_departmental_handoffs_case_status", "case_id", "status"),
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
    support_plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("support_plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    support_plan_task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("support_plan_tasks.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="approved")
    assigned_owner: Mapped[str | None] = mapped_column(String(128), nullable=True)
    recipient_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    acknowledgment_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    next_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    task_summary: Mapped[str] = mapped_column(Text, nullable=False)
    outcome_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    outcome_evidence: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    declined_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    escalation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_confirmed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    delivery_provider_status: Mapped[str | None] = mapped_column(String(128), nullable=True)
    manual_delivery_method: Mapped[str | None] = mapped_column(String(128), nullable=True)
    manual_delivery_recorded_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    manual_delivery_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    verification_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    department: Mapped[Department] = relationship()
    proposals: Mapped[list[AlternativeRoutingProposal]] = relationship(
        back_populates="handoff",
        cascade="all, delete-orphan",
        order_by="AlternativeRoutingProposal.created_at.desc()",
    )


class AlternativeRoutingProposal(Base):
    """Coordinator-reviewed alternative routing proposal for declined or blocked handoffs."""

    __tablename__ = "alternative_routing_proposals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_review', 'approved', 'rejected')",
            name="ck_alternative_routing_proposals_status",
        ),
        Index("ix_alt_proposals_handoff", "handoff_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    handoff_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departmental_handoffs.id", ondelete="CASCADE"),
        nullable=False,
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cases.id", ondelete="CASCADE"),
        nullable=False,
    )
    target_department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_review"
    )
    proposed_by: Mapped[str] = mapped_column(String(128), nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    handoff: Mapped[DepartmentalHandoff] = relationship(back_populates="proposals")
    target_department: Mapped[Department] = relationship()


class CommunicationRecord(Base):
    """Permission-filtered email preview and provider-verified dispatch log."""

    __tablename__ = "communication_records"
    __table_args__ = (
        CheckConstraint(
            "category IN ('referral', 'progress', 'resolution_report')",
            name="ck_communication_records_category",
        ),
        Index("ix_communication_records_case_created", "case_id", "created_at"),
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
    handoff_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departmental_handoffs.id", ondelete="SET NULL"),
        nullable=True,
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient_label: Mapped[str] = mapped_column(String(200), nullable=False)
    recipient_address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    body_preview: Mapped[str] = mapped_column(Text, nullable=False)
    authorized_attachments: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    provider_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provider_delivery_status: Mapped[str | None] = mapped_column(String(128), nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class CaseOutcome(Base):
    """Persisted final resolution draft and coordinator-approved case closure."""

    __tablename__ = "case_outcomes"
    __table_args__ = (
        CheckConstraint(
            "outcome_state IN ('open', 'escalated_open', 'resolved_pending_approval', 'closed')",
            name="ck_case_outcomes_state",
        ),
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
        unique=True,
    )
    outcome_state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="open"
    )
    original_concern_summary: Mapped[str] = mapped_column(Text, nullable=False)
    departments_and_actions_summary: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_outcome: Mapped[str] = mapped_column(Text, nullable=False, default="")
    next_steps: Mapped[str] = mapped_column(Text, nullable=False, default="")
    authorized_contact: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    completion_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_final_approved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    student_notification_confirmed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    student_notification_method: Mapped[str | None] = mapped_column(String(128), nullable=True)
    student_notification_recorded_by: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    student_notification_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    closure_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
