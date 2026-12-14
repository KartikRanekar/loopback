"""Create Feature 04 follow-through, communication, and outcome tables.

Revision ID: 0005_feature_04_follow_through
Revises: 0004_feature_03_routing_plans
Create Date: 2026-12-14
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0005_feature_04_follow_through"
down_revision = "0004_feature_03_routing_plans"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "departmental_handoffs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("support_plan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("support_plan_task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default=sa.text("'approved'"),
            nullable=False,
        ),
        sa.Column("assigned_owner", sa.String(length=128), nullable=True),
        sa.Column("recipient_email", sa.String(length=255), nullable=True),
        sa.Column("acknowledgment_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_action", sa.Text(), nullable=True),
        sa.Column("task_summary", sa.Text(), nullable=False),
        sa.Column("outcome_notes", sa.Text(), nullable=True),
        sa.Column(
            "outcome_evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("declined_reason", sa.Text(), nullable=True),
        sa.Column("escalation_reason", sa.Text(), nullable=True),
        sa.Column(
            "delivery_confirmed",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("delivery_provider_status", sa.String(length=128), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["support_plan_id"], ["support_plans.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["support_plan_task_id"], ["support_plan_tasks.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("support_plan_task_id"),
        sa.CheckConstraint(
            "status IN ('draft', 'approved', 'sent', 'awaiting_acceptance', "
            "'accepted', 'in_progress', 'completed', 'declined', 'overdue', 'escalated')",
            name="ck_departmental_handoffs_status",
        ),
    )
    op.create_index(
        "ix_departmental_handoffs_case_status",
        "departmental_handoffs",
        ["case_id", "status"],
        unique=False,
    )

    op.create_table(
        "alternative_routing_proposals",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("handoff_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default=sa.text("'pending_review'"),
            nullable=False,
        ),
        sa.Column("proposed_by", sa.String(length=128), nullable=False),
        sa.Column("reviewed_by", sa.String(length=128), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["handoff_id"], ["departmental_handoffs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["target_department_id"], ["departments.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "status IN ('pending_review', 'approved', 'rejected')",
            name="ck_alternative_routing_proposals_status",
        ),
    )
    op.create_index(
        "ix_alt_proposals_handoff",
        "alternative_routing_proposals",
        ["handoff_id"],
        unique=False,
    )

    op.create_table(
        "communication_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("handoff_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("recipient_label", sa.String(length=200), nullable=False),
        sa.Column("recipient_address", sa.String(length=255), nullable=True),
        sa.Column("subject", sa.String(length=300), nullable=False),
        sa.Column("body_preview", sa.Text(), nullable=False),
        sa.Column(
            "authorized_attachments",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("provider_name", sa.String(length=64), nullable=True),
        sa.Column("provider_delivery_status", sa.String(length=128), nullable=True),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.String(length=128), nullable=False),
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
            ["handoff_id"], ["departmental_handoffs.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "category IN ('referral', 'progress', 'resolution_report')",
            name="ck_communication_records_category",
        ),
    )
    op.create_index(
        "ix_communication_records_case_created",
        "communication_records",
        ["case_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "case_outcomes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "outcome_state",
            sa.String(length=32),
            server_default=sa.text("'open'"),
            nullable=False,
        ),
        sa.Column("original_concern_summary", sa.Text(), nullable=False),
        sa.Column("departments_and_actions_summary", sa.Text(), nullable=False),
        sa.Column(
            "resolution_outcome",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
        ),
        sa.Column(
            "next_steps",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
        ),
        sa.Column(
            "authorized_contact",
            sa.String(length=255),
            server_default=sa.text("''"),
            nullable=False,
        ),
        sa.Column("completion_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "is_final_approved",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_by", sa.String(length=128), nullable=True),
        sa.Column("closure_notes", sa.Text(), nullable=True),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id"),
        sa.CheckConstraint(
            "outcome_state IN ('open', 'escalated_open', 'resolved_pending_approval', 'closed')",
            name="ck_case_outcomes_state",
        ),
    )


def downgrade() -> None:
    op.drop_table("case_outcomes")
    op.drop_index("ix_communication_records_case_created", table_name="communication_records")
    op.drop_table("communication_records")
    op.drop_index("ix_alt_proposals_handoff", table_name="alternative_routing_proposals")
    op.drop_table("alternative_routing_proposals")
    op.drop_index("ix_departmental_handoffs_case_status", table_name="departmental_handoffs")
    op.drop_table("departmental_handoffs")
