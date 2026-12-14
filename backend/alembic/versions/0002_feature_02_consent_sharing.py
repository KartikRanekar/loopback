"""Create Feature 02 consent and information-sharing tables.

Revision ID: 0002_feature_02_consent_sharing
Revises: 0001_feature_01_intake
Create Date: 2026-12-13
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0002_feature_02_consent_sharing"
down_revision = "0001_feature_01_intake"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "departments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("department_code", sa.String(length=64), nullable=False),
        sa.Column("department_name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("department_code", name="uq_departments_code"),
    )
    op.create_index("ix_departments_active", "departments", ["is_active"], unique=False)

    op.create_table(
        "department_access_rules",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=48), nullable=False),
        sa.Column("information_category", sa.String(length=64), nullable=False),
        sa.Column(
            "permitted_purposes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "department_id",
            "role",
            "information_category",
            name="uq_department_access_rules_dept_role_cat",
        ),
    )
    op.create_index(
        "ix_department_access_rules_dept_active",
        "department_access_rules",
        ["department_id", "is_active"],
        unique=False,
    )

    op.create_table(
        "institutional_policies",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("information_category", sa.String(length=64), nullable=False),
        sa.Column("department_code", sa.String(length=64), nullable=True),
        sa.Column("purpose", sa.String(length=128), nullable=True),
        sa.Column("effect", sa.String(length=16), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "effect IN ('allow', 'deny')",
            name="ck_institutional_policies_effect",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_institutional_policies_active_cat",
        "institutional_policies",
        ["is_active", "information_category"],
        unique=False,
    )

    op.create_table(
        "consents",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("consent_status", sa.String(length=32), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.Column(
            "consent_version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column("consent_source", sa.String(length=64), nullable=False),
        sa.Column("recorded_by", sa.String(length=128), nullable=False),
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
        sa.CheckConstraint(
            "consent_status IN ('granted', 'partially_granted', 'pending', "
            "'revoked', 'expired', 'incomplete')",
            name="ck_consents_status",
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_consents_case_created",
        "consents",
        ["case_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "consent_scopes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("consent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_code", sa.String(length=64), nullable=False),
        sa.Column("information_category", sa.String(length=64), nullable=False),
        sa.Column(
            "permitted_purposes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("is_granted", sa.Boolean(), nullable=False),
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
        sa.ForeignKeyConstraint(["consent_id"], ["consents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "consent_id",
            "department_code",
            "information_category",
            name="uq_consent_scopes_consent_dept_cat",
        ),
    )
    op.create_index(
        "ix_consent_scopes_consent_dept",
        "consent_scopes",
        ["consent_id", "department_code"],
        unique=False,
    )

    op.create_table(
        "consent_audit_history",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("consent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=48), nullable=False),
        sa.Column("consent_version", sa.Integer(), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=True),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column(
            "scopes_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("actor_type", sa.String(length=64), nullable=False),
        sa.Column("actor_id", sa.String(length=128), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["consent_id"], ["consents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_consent_audit_history_case_created",
        "consent_audit_history",
        ["case_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_consent_audit_history_consent_created",
        "consent_audit_history",
        ["consent_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "sharing_plans",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("consent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("plan_status", sa.String(length=48), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=128), nullable=False),
        sa.Column(
            "blocked_reasons",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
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
        sa.CheckConstraint(
            "plan_status IN ('fully_authorized', 'partially_authorized', "
            "'blocked', 'awaiting_consent')",
            name="ck_sharing_plans_status",
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["consent_id"], ["consents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_sharing_plans_case_created",
        "sharing_plans",
        ["case_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "sharing_plan_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("sharing_plan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("authorization_status", sa.String(length=48), nullable=False),
        sa.Column("requested_purpose", sa.String(length=128), nullable=False),
        sa.Column(
            "requested_categories",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "permitted_categories",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "filtered_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "excluded_categories",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "blocked_reasons",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("coordinator_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "authorization_status IN ('authorized', 'partially_authorized', "
            "'blocked', 'awaiting_consent')",
            name="ck_sharing_plan_items_status",
        ),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["sharing_plan_id"], ["sharing_plans.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "sharing_plan_id",
            "department_id",
            name="uq_sharing_plan_items_plan_dept",
        ),
    )
    op.create_index(
        "ix_sharing_plan_items_plan",
        "sharing_plan_items",
        ["sharing_plan_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_sharing_plan_items_plan", table_name="sharing_plan_items")
    op.drop_table("sharing_plan_items")
    op.drop_index("ix_sharing_plans_case_created", table_name="sharing_plans")
    op.drop_table("sharing_plans")
    op.drop_index(
        "ix_consent_audit_history_consent_created",
        table_name="consent_audit_history",
    )
    op.drop_index(
        "ix_consent_audit_history_case_created",
        table_name="consent_audit_history",
    )
    op.drop_table("consent_audit_history")
    op.drop_index("ix_consent_scopes_consent_dept", table_name="consent_scopes")
    op.drop_table("consent_scopes")
    op.drop_index("ix_consents_case_created", table_name="consents")
    op.drop_table("consents")
    op.drop_index(
        "ix_institutional_policies_active_cat",
        table_name="institutional_policies",
    )
    op.drop_table("institutional_policies")
    op.drop_index(
        "ix_department_access_rules_dept_active",
        table_name="department_access_rules",
    )
    op.drop_table("department_access_rules")
    op.drop_index("ix_departments_active", table_name="departments")
    op.drop_table("departments")
