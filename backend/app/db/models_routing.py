from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models_consent import Department

SUPPORT_PLAN_STATUS_VALUES = (
    "draft",
    "validated",
    "blocked",
    "approved_for_feature_04",
)

ROUTING_ROLE_VALUES = (
    "primary",
    "supporting",
    "conditional",
    "alternative",
)

SUPPORT_TASK_STATUS_VALUES = (
    "proposed",
    "draft",
    "approved",
)


class SupportPlan(Base):
    """Persisted Feature 03 coordinated multi-team support plan."""

    __tablename__ = "support_plans"
    __table_args__ = (
        CheckConstraint(
            "plan_status IN ('draft', 'validated', 'blocked', 'approved_for_feature_04')",
            name="ck_support_plans_status",
        ),
        Index("ix_support_plans_status", "plan_status"),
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
    sharing_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sharing_plans.id", ondelete="SET NULL"),
        nullable=True,
    )
    plan_status: Mapped[str] = mapped_column(
        String(48), nullable=False, default="draft"
    )
    plan_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    validation_status: Mapped[str] = mapped_column(String(64), nullable=False)
    blocking_reasons: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    recommendations_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    consulted_sources: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    directory_freshness: Mapped[str] = mapped_column(String(128), nullable=False)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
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

    tasks: Mapped[list[SupportPlanTask]] = relationship(
        back_populates="support_plan",
        cascade="all, delete-orphan",
        order_by="SupportPlanTask.sequence_order.asc()",
    )


class SupportPlanTask(Base):
    """Individual departmental support task inside a coordinated SupportPlan."""

    __tablename__ = "support_plan_tasks"
    __table_args__ = (
        CheckConstraint(
            "role IN ('primary', 'supporting', 'conditional', 'alternative')",
            name="ck_support_plan_tasks_role",
        ),
        CheckConstraint(
            "task_status IN ('proposed', 'draft', 'approved')",
            name="ck_support_plan_tasks_status",
        ),
        Index("ix_support_plan_tasks_plan_seq", "support_plan_id", "sequence_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    support_plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("support_plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False)
    task_title: Mapped[str] = mapped_column(String(200), nullable=False)
    requirement_addressed: Mapped[str] = mapped_column(String(500), nullable=False)
    task_description: Mapped[str] = mapped_column(Text, nullable=False)
    selection_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    permitted_categories: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    depends_on_task_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    condition_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_references: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    task_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="proposed"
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

    support_plan: Mapped[SupportPlan] = relationship(back_populates="tasks")
    department: Mapped[Department] = relationship()
