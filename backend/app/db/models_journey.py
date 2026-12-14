"""Simplified student journey: sharing choices -> support roadmap -> timeline & outcome.

These tables are versioned per case and deliberately separate from the earlier
consent/routing/handoff tables, whose rows are kept as history and never rewritten.
"""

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
from app.db.models_consent import Department


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )


def _fk(target: str, ondelete: str = "CASCADE") -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), ForeignKey(target, ondelete=ondelete), nullable=False
    )


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


def _updated() -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class JourneySharingPlan(Base):
    """One version of a student's department choices. At most one is active per case."""

    __tablename__ = "journey_sharing_plans"
    __table_args__ = (
        CheckConstraint(
            "status IN ('recommended', 'proposed', 'approved', 'superseded')",
            name="ck_journey_sharing_plans_status",
        ),
        UniqueConstraint("case_id", "version", name="uq_journey_sharing_plans_case_version"),
        Index(
            "uq_journey_sharing_plans_active",
            "case_id",
            unique=True,
            postgresql_where=text("status <> 'superseded'"),
            sqlite_where=text("status <> 'superseded'"),
        ),
    )

    id: Mapped[uuid.UUID] = _pk()
    case_id: Mapped[uuid.UUID] = _fk("cases.id")
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(String(128))
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()

    departments: Mapped[list[JourneySharingDepartment]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="JourneySharingDepartment.position.asc()",
        lazy="selectin",
    )


class JourneySharingDepartment(Base):
    """A recommended department, what would be shared with it, and the student's decision."""

    __tablename__ = "journey_sharing_departments"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('pending', 'approved', 'rejected')",
            name="ck_journey_sharing_departments_decision",
        ),
        # Only an approved department may ever hold a shareable snapshot.
        CheckConstraint(
            "approved_snapshot IS NULL OR (decision = 'approved' AND is_selected)",
            name="ck_journey_sharing_departments_snapshot",
        ),
        UniqueConstraint("plan_id", "department_id", name="uq_journey_sharing_departments"),
        Index("ix_journey_sharing_departments_department", "department_id"),
    )

    id: Mapped[uuid.UUID] = _pk()
    plan_id: Mapped[uuid.UUID] = _fk("journey_sharing_plans.id")
    department_id: Mapped[uuid.UUID] = _fk("departments.id", "RESTRICT")
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    why_relevant: Mapped[str] = mapped_column(Text, nullable=False)
    problem_addressed: Mapped[str] = mapped_column(Text, nullable=False)
    assistance: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    is_selected: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    expected_help: Mapped[str | None] = mapped_column(Text)
    proposed_items: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    proposal_hash: Mapped[str | None] = mapped_column(String(64))
    decision: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pending", server_default=text("'pending'")
    )
    decided_hash: Mapped[str | None] = mapped_column(String(64))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[str | None] = mapped_column(String(128))
    approved_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()

    plan: Mapped[JourneySharingPlan] = relationship(back_populates="departments")
    department: Mapped[Department] = relationship(lazy="selectin")


class JourneyRoadmap(Base):
    """One version of the support roadmap, tied to the exact sharing plan it was built from."""

    __tablename__ = "journey_roadmaps"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'approved', 'superseded')", name="ck_journey_roadmaps_status"
        ),
        UniqueConstraint("case_id", "version", name="uq_journey_roadmaps_case_version"),
        Index("ix_journey_roadmaps_sharing_plan", "sharing_plan_id"),
        Index(
            "uq_journey_roadmaps_active",
            "case_id",
            unique=True,
            postgresql_where=text("status <> 'superseded'"),
            sqlite_where=text("status <> 'superseded'"),
        ),
    )

    id: Mapped[uuid.UUID] = _pk()
    case_id: Mapped[uuid.UUID] = _fk("cases.id")
    sharing_plan_id: Mapped[uuid.UUID] = _fk("journey_sharing_plans.id")
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    problem_statement: Mapped[str] = mapped_column(Text, nullable=False)
    expected_outcome: Mapped[str] = mapped_column(Text, nullable=False)
    plan_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(String(128))
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()

    actions: Mapped[list[JourneyAction]] = relationship(
        back_populates="roadmap",
        cascade="all, delete-orphan",
        order_by="JourneyAction.sequence.asc()",
        lazy="selectin",
    )


class JourneyAction(Base):
    """A departmental action and, once the roadmap is approved, its timeline entry."""

    __tablename__ = "journey_actions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed')", name="ck_journey_actions_status"
        ),
        CheckConstraint(
            "(status = 'completed') = (actual_completed_at IS NOT NULL)",
            name="ck_journey_actions_completion_recorded",
        ),
        CheckConstraint("estimated_days BETWEEN 1 AND 30", name="ck_journey_actions_days"),
        UniqueConstraint("roadmap_id", "action_key", name="uq_journey_actions_key"),
        Index("ix_journey_actions_department", "department_id"),
    )

    id: Mapped[uuid.UUID] = _pk()
    roadmap_id: Mapped[uuid.UUID] = _fk("journey_roadmaps.id")
    department_id: Mapped[uuid.UUID] = _fk("departments.id", "RESTRICT")
    action_key: Mapped[str] = mapped_column(String(32), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    why_needed: Mapped[str] = mapped_column(Text, nullable=False)
    how_it_helps: Mapped[str] = mapped_column(Text, nullable=False)
    expected_outcome: Mapped[str] = mapped_column(Text, nullable=False)
    deliverable: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_days: Mapped[int] = mapped_column(Integer, nullable=False)
    depends_on: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    planned_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    planned_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="planned", server_default=text("'planned'")
    )
    actual_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    actual_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result_summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()

    roadmap: Mapped[JourneyRoadmap] = relationship(back_populates="actions")
    department: Mapped[Department] = relationship(lazy="selectin")


class JourneyActionUpdate(Base):
    """Append-only record of real progress reported by a department."""

    __tablename__ = "journey_action_updates"
    __table_args__ = (
        CheckConstraint(
            "status IN ('in_progress', 'completed')", name="ck_journey_action_updates_status"
        ),
        Index("ix_journey_action_updates_action", "action_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = _pk()
    action_id: Mapped[uuid.UUID] = _fk("journey_actions.id")
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_by: Mapped[str] = mapped_column(String(128), nullable=False)
    recorded_role: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = _created()


class JourneyOutcome(Base):
    """Student-facing summary for one exact state of an approved roadmap."""

    __tablename__ = "journey_outcomes"
    __table_args__ = (
        UniqueConstraint("roadmap_id", "state_hash", name="uq_journey_outcomes_state"),
        Index("ix_journey_outcomes_case", "case_id"),
    )

    id: Mapped[uuid.UUID] = _pk()
    case_id: Mapped[uuid.UUID] = _fk("cases.id")
    roadmap_id: Mapped[uuid.UUID] = _fk("journey_roadmaps.id")
    state_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = _created()


class JourneyEmailDelivery(Base):
    """Delivery record. One row per outcome and recipient, so retries cannot multiply sends."""

    __tablename__ = "journey_email_deliveries"
    __table_args__ = (
        CheckConstraint(
            "status IN ('sending', 'sent', 'failed')", name="ck_journey_email_deliveries_status"
        ),
        UniqueConstraint("outcome_id", "recipient", name="uq_journey_email_deliveries"),
        Index("ix_journey_email_deliveries_case", "case_id"),
    )

    id: Mapped[uuid.UUID] = _pk()
    case_id: Mapped[uuid.UUID] = _fk("cases.id")
    outcome_id: Mapped[uuid.UUID] = _fk("journey_outcomes.id")
    recipient: Mapped[str] = mapped_column(String(320), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    provider_name: Mapped[str | None] = mapped_column(String(64))
    provider_message_id: Mapped[str | None] = mapped_column(String(255))
    error_detail: Mapped[str | None] = mapped_column(Text)
    requested_by: Mapped[str] = mapped_column(String(128), nullable=False)
    last_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()
