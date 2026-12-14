"""Complete Feature 02: denied consent, plan approval, and case documents.

Revision ID: 0003_feature_02_completions
Revises: 0002_feature_02_consent_sharing
Create Date: 2026-12-13
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0003_feature_02_completions"
down_revision = "0002_feature_02_consent_sharing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_consents_status", "consents", type_="check")
    op.create_check_constraint(
        "ck_consents_status",
        "consents",
        "consent_status IN ('granted', 'partially_granted', 'pending', "
        "'denied', 'revoked', 'expired', 'incomplete')",
    )

    op.add_column(
        "sharing_plans",
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "sharing_plans",
        sa.Column("approved_by", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "sharing_plans",
        sa.Column("approval_note", sa.Text(), nullable=True),
    )

    op.create_table(
        "case_documents",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=True),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("storage_path", sa.String(length=512), nullable=True),
        sa.Column("sha256_hash", sa.String(length=64), nullable=True),
        sa.Column(
            "required_for_departments",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "verification_state",
            sa.String(length=32),
            server_default=sa.text("'not_provided'"),
            nullable=False,
        ),
        sa.Column("verification_note", sa.Text(), nullable=True),
        sa.Column("requested_by", sa.String(length=128), nullable=True),
        sa.Column("uploaded_by", sa.String(length=128), nullable=True),
        sa.Column("verified_by", sa.String(length=128), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "verification_state IN ('not_provided', 'uploaded', "
            "'verification_required', 'approved', 'rejected')",
            name="ck_case_documents_verification_state",
        ),
    )
    op.create_index(
        "ix_case_documents_case_created",
        "case_documents",
        ["case_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_case_documents_case_created", table_name="case_documents")
    op.drop_table("case_documents")

    op.drop_column("sharing_plans", "approval_note")
    op.drop_column("sharing_plans", "approved_by")
    op.drop_column("sharing_plans", "approved_at")

    op.drop_constraint("ck_consents_status", "consents", type_="check")
    op.create_check_constraint(
        "ck_consents_status",
        "consents",
        "consent_status IN ('granted', 'partially_granted', 'pending', "
        "'revoked', 'expired', 'incomplete')",
    )
