"""Add the simplified student journey (sharing, roadmap, timeline, outcome, email).

Purely additive: no existing Feature 02-04 table or row is altered or removed.

Revision ID: 0007_simplified_student_journey
Revises: 0006_feature_04_state_machine
Create Date: 2026-12-15
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0007_simplified_student_journey"
down_revision = "0006_feature_04_state_machine"
branch_labels = None
depends_on = None


def _id() -> sa.Column:
    return sa.Column(
        "id",
        postgresql.UUID(as_uuid=True),
        server_default=sa.text("gen_random_uuid()"),
        primary_key=True,
    )


def _ref(name: str, target: str, ondelete: str = "CASCADE") -> sa.Column:
    return sa.Column(
        name,
        postgresql.UUID(as_uuid=True),
        sa.ForeignKey(target, ondelete=ondelete),
        nullable=False,
    )


def _ts(name: str, *, now: bool = False) -> sa.Column:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        server_default=sa.text("now()") if now else None,
        nullable=not now,
    )


def _text(name: str, *, nullable: bool = False) -> sa.Column:
    return sa.Column(name, sa.Text(), nullable=nullable)


def _str(name: str, length: int, *, nullable: bool = False, default: str | None = None):
    return sa.Column(
        name,
        sa.String(length),
        nullable=nullable,
        server_default=sa.text(f"'{default}'") if default else None,
    )


def _json_list(name: str) -> sa.Column:
    return sa.Column(
        name, postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False
    )


def upgrade() -> None:
    op.add_column("cases", _str("student_email", 320, nullable=True))
    op.add_column("cases", _str("student_actor_id", 128, nullable=True))
    op.create_index("ix_cases_student_actor_id", "cases", ["student_actor_id"])

    op.create_table(
        "journey_sharing_plans",
        _id(),
        _ref("case_id", "cases.id"),
        sa.Column("version", sa.Integer(), nullable=False),
        _str("status", 32),
        _str("model_name", 128),
        _str("prompt_version", 64),
        _str("created_by", 128),
        _ts("approved_at"),
        _str("approved_by", 128, nullable=True),
        _ts("superseded_at"),
        _ts("created_at", now=True),
        _ts("updated_at", now=True),
        sa.CheckConstraint(
            "status IN ('recommended', 'proposed', 'approved', 'superseded')",
            name="ck_journey_sharing_plans_status",
        ),
        sa.UniqueConstraint("case_id", "version", name="uq_journey_sharing_plans_case_version"),
    )
    op.create_index(
        "uq_journey_sharing_plans_active",
        "journey_sharing_plans",
        ["case_id"],
        unique=True,
        postgresql_where=sa.text("status <> 'superseded'"),
    )

    op.create_table(
        "journey_sharing_departments",
        _id(),
        _ref("plan_id", "journey_sharing_plans.id"),
        _ref("department_id", "departments.id", "RESTRICT"),
        sa.Column("position", sa.Integer(), nullable=False),
        _text("why_relevant"),
        _text("problem_addressed"),
        _text("assistance"),
        _text("explanation"),
        sa.Column("is_selected", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        _text("expected_help", nullable=True),
        _json_list("proposed_items"),
        _str("proposal_hash", 64, nullable=True),
        _str("decision", 16, default="pending"),
        _str("decided_hash", 64, nullable=True),
        _ts("decided_at"),
        _str("decided_by", 128, nullable=True),
        sa.Column("approved_snapshot", postgresql.JSONB(), nullable=True),
        _ts("created_at", now=True),
        _ts("updated_at", now=True),
        sa.CheckConstraint(
            "decision IN ('pending', 'approved', 'rejected')",
            name="ck_journey_sharing_departments_decision",
        ),
        sa.CheckConstraint(
            "approved_snapshot IS NULL OR (decision = 'approved' AND is_selected)",
            name="ck_journey_sharing_departments_snapshot",
        ),
        sa.UniqueConstraint("plan_id", "department_id", name="uq_journey_sharing_departments"),
    )
    op.create_index(
        "ix_journey_sharing_departments_department",
        "journey_sharing_departments",
        ["department_id"],
    )

    op.create_table(
        "journey_roadmaps",
        _id(),
        _ref("case_id", "cases.id"),
        _ref("sharing_plan_id", "journey_sharing_plans.id"),
        sa.Column("version", sa.Integer(), nullable=False),
        _str("status", 32),
        _text("problem_statement"),
        _text("expected_outcome"),
        _str("plan_hash", 64),
        _str("model_name", 128),
        _str("prompt_version", 64),
        _ts("approved_at"),
        _str("approved_by", 128, nullable=True),
        _ts("superseded_at"),
        _ts("created_at", now=True),
        _ts("updated_at", now=True),
        sa.CheckConstraint(
            "status IN ('draft', 'approved', 'superseded')", name="ck_journey_roadmaps_status"
        ),
        sa.UniqueConstraint("case_id", "version", name="uq_journey_roadmaps_case_version"),
    )
    op.create_index("ix_journey_roadmaps_sharing_plan", "journey_roadmaps", ["sharing_plan_id"])
    op.create_index(
        "uq_journey_roadmaps_active",
        "journey_roadmaps",
        ["case_id"],
        unique=True,
        postgresql_where=sa.text("status <> 'superseded'"),
    )

    op.create_table(
        "journey_actions",
        _id(),
        _ref("roadmap_id", "journey_roadmaps.id"),
        _ref("department_id", "departments.id", "RESTRICT"),
        _str("action_key", 32),
        sa.Column("sequence", sa.Integer(), nullable=False),
        _str("title", 200),
        _text("description"),
        _text("why_needed"),
        _text("how_it_helps"),
        _text("expected_outcome"),
        _text("deliverable"),
        sa.Column("estimated_days", sa.Integer(), nullable=False),
        _json_list("depends_on"),
        _ts("planned_start"),
        _ts("planned_end"),
        _str("status", 16, default="planned"),
        _ts("actual_started_at"),
        _ts("actual_completed_at"),
        _text("result_summary", nullable=True),
        _ts("created_at", now=True),
        _ts("updated_at", now=True),
        sa.CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed')", name="ck_journey_actions_status"
        ),
        sa.CheckConstraint(
            "(status = 'completed') = (actual_completed_at IS NOT NULL)",
            name="ck_journey_actions_completion_recorded",
        ),
        sa.CheckConstraint("estimated_days BETWEEN 1 AND 30", name="ck_journey_actions_days"),
        sa.UniqueConstraint("roadmap_id", "action_key", name="uq_journey_actions_key"),
    )
    op.create_index("ix_journey_actions_department", "journey_actions", ["department_id"])

    op.create_table(
        "journey_action_updates",
        _id(),
        _ref("action_id", "journey_actions.id"),
        _str("status", 16),
        _text("note"),
        _str("recorded_by", 128),
        _str("recorded_role", 32),
        _ts("created_at", now=True),
        sa.CheckConstraint(
            "status IN ('in_progress', 'completed')", name="ck_journey_action_updates_status"
        ),
    )
    op.create_index(
        "ix_journey_action_updates_action", "journey_action_updates", ["action_id", "created_at"]
    )

    op.create_table(
        "journey_outcomes",
        _id(),
        _ref("case_id", "cases.id"),
        _ref("roadmap_id", "journey_roadmaps.id"),
        _str("state_hash", 64),
        sa.Column("content", postgresql.JSONB(), nullable=False),
        _str("model_name", 128),
        _str("prompt_version", 64),
        _ts("created_at", now=True),
        sa.UniqueConstraint("roadmap_id", "state_hash", name="uq_journey_outcomes_state"),
    )
    op.create_index("ix_journey_outcomes_case", "journey_outcomes", ["case_id"])

    op.create_table(
        "journey_email_deliveries",
        _id(),
        _ref("case_id", "cases.id"),
        _ref("outcome_id", "journey_outcomes.id"),
        _str("recipient", 320),
        _str("status", 16),
        sa.Column("attempts", sa.Integer(), nullable=False),
        _str("provider_name", 64, nullable=True),
        _str("provider_message_id", 255, nullable=True),
        _text("error_detail", nullable=True),
        _str("requested_by", 128),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=False),
        _ts("sent_at"),
        _ts("created_at", now=True),
        sa.CheckConstraint(
            "status IN ('sending', 'sent', 'failed')", name="ck_journey_email_deliveries_status"
        ),
        sa.UniqueConstraint("outcome_id", "recipient", name="uq_journey_email_deliveries"),
    )
    op.create_index("ix_journey_email_deliveries_case", "journey_email_deliveries", ["case_id"])

    # The app connects as the table owner. Without RLS, Supabase's public REST API
    # could expose these rows to anyone holding the anon key.
    for table in _TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


_TABLES = (
    "journey_sharing_plans",
    "journey_sharing_departments",
    "journey_roadmaps",
    "journey_actions",
    "journey_action_updates",
    "journey_outcomes",
    "journey_email_deliveries",
)


def downgrade() -> None:
    for table in reversed(_TABLES):
        op.drop_table(table)
    op.drop_index("ix_cases_student_actor_id", table_name="cases")
    op.drop_column("cases", "student_actor_id")
    op.drop_column("cases", "student_email")
