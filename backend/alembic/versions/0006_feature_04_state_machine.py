"""Add Feature 04 verification, manual delivery, and student notification fields.

Revision ID: 0006_feature_04_state_machine
Revises: 0005_feature_04_follow_through
Create Date: 2026-12-14
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0006_feature_04_state_machine"
down_revision = "0005_feature_04_follow_through"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_departmental_handoffs_status", "departmental_handoffs", type_="check"
    )
    op.create_check_constraint(
        "ck_departmental_handoffs_status",
        "departmental_handoffs",
        "status IN ('draft', 'approved', 'sent', 'awaiting_acceptance', "
        "'accepted', 'in_progress', 'completed_pending_verification', 'verified', "
        "'completed', 'declined', 'overdue', 'escalated')",
    )

    op.add_column(
        "departmental_handoffs",
        sa.Column("manual_delivery_method", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "departmental_handoffs",
        sa.Column("manual_delivery_recorded_by", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "departmental_handoffs",
        sa.Column("manual_delivery_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "departmental_handoffs",
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "departmental_handoffs",
        sa.Column("verified_by", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "departmental_handoffs",
        sa.Column("verification_note", sa.Text(), nullable=True),
    )

    op.add_column(
        "case_outcomes",
        sa.Column(
            "student_notification_confirmed",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "case_outcomes",
        sa.Column("student_notification_method", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "case_outcomes",
        sa.Column(
            "student_notification_recorded_by", sa.String(length=128), nullable=True
        ),
    )
    op.add_column(
        "case_outcomes",
        sa.Column("student_notification_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("case_outcomes", "student_notification_at")
    op.drop_column("case_outcomes", "student_notification_recorded_by")
    op.drop_column("case_outcomes", "student_notification_method")
    op.drop_column("case_outcomes", "student_notification_confirmed")

    op.drop_column("departmental_handoffs", "verification_note")
    op.drop_column("departmental_handoffs", "verified_by")
    op.drop_column("departmental_handoffs", "verified_at")
    op.drop_column("departmental_handoffs", "manual_delivery_at")
    op.drop_column("departmental_handoffs", "manual_delivery_recorded_by")
    op.drop_column("departmental_handoffs", "manual_delivery_method")

    op.drop_constraint(
        "ck_departmental_handoffs_status", "departmental_handoffs", type_="check"
    )
    op.create_check_constraint(
        "ck_departmental_handoffs_status",
        "departmental_handoffs",
        "status IN ('draft', 'approved', 'sent', 'awaiting_acceptance', "
        "'accepted', 'in_progress', 'completed', 'declined', 'overdue', 'escalated')",
    )
