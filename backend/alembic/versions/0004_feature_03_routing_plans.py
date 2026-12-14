"""Create Feature 03 support_plans and support_plan_tasks tables.

Revision ID: 0004_feature_03_routing_plans
Revises: 0003_feature_02_completions
Create Date: 2026-12-13
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0004_feature_03_routing_plans"
down_revision = "0003_feature_02_completions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "support_plans",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sharing_plan_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "plan_status",
            sa.String(length=48),
            server_default=sa.text("'draft'"),
            nullable=False,
        ),
        sa.Column(
            "plan_version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column("validation_status", sa.String(length=64), nullable=False),
        sa.Column(
            "blocking_reasons",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "recommendations_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "consulted_sources",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("directory_freshness", sa.String(length=128), nullable=False),
        sa.Column("created_by", sa.String(length=128), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by", sa.String(length=128), nullable=True),
        sa.Column("approval_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["sharing_plan_id"], ["sharing_plans.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id"),
        sa.CheckConstraint(
            "plan_status IN ('draft', 'validated', 'blocked', 'approved_for_feature_04')",
            name="ck_support_plans_status",
        ),
    )
    op.create_index("ix_support_plans_status", "support_plans", ["plan_status"], unique=False)

    op.create_table(
        "support_plan_tasks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("support_plan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("sequence_order", sa.Integer(), nullable=False),
        sa.Column("task_title", sa.String(length=200), nullable=False),
        sa.Column("requirement_addressed", sa.String(length=500), nullable=False),
        sa.Column("task_description", sa.Text(), nullable=False),
        sa.Column("selection_rationale", sa.Text(), nullable=False),
        sa.Column(
            "priority",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column(
            "permitted_categories",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "depends_on_task_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("condition_note", sa.Text(), nullable=True),
        sa.Column(
            "evidence_references",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "task_status",
            sa.String(length=32),
            server_default=sa.text("'proposed'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["support_plan_id"], ["support_plans.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["department_id"], ["departments.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "role IN ('primary', 'supporting', 'conditional', 'alternative')",
            name="ck_support_plan_tasks_role",
        ),
        sa.CheckConstraint(
            "task_status IN ('proposed', 'draft', 'approved')",
            name="ck_support_plan_tasks_status",
        ),
    )
    op.create_index(
        "ix_support_plan_tasks_plan_seq",
        "support_plan_tasks",
        ["support_plan_id", "sequence_order"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_support_plan_tasks_plan_seq", table_name="support_plan_tasks")
    op.drop_table("support_plan_tasks")
    op.drop_index("ix_support_plans_status", table_name="support_plans")
    op.drop_table("support_plans")
