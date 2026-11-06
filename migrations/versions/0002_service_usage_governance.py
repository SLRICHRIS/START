"""Add service-use governance without changing inference accounting.

Revision ID: 0002
Revises: 0001
"""

from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "governance_observations",
        sa.Column("team", sa.String(64), nullable=False),
        sa.Column("service", sa.String(64), nullable=False),
        sa.Column("access_route", sa.String(24), nullable=False),
        sa.Column("approval_status", sa.String(16), nullable=False),
        sa.Column("approval_reference", sa.String(64), nullable=True),
        sa.Column("funding_basis", sa.String(32), nullable=False),
        sa.Column("funding_reference", sa.String(64), nullable=True),
        sa.Column("claimed_provider", sa.String(64), nullable=True),
        sa.Column("claimed_model", sa.String(128), nullable=True),
        sa.Column("model_evidence", sa.String(24), nullable=False),
        sa.Column("model_reference", sa.String(64), nullable=True),
        sa.Column("data_classification", sa.String(16), nullable=False),
        sa.Column("data_review_status", sa.String(16), nullable=False),
        sa.Column("data_review_reference", sa.String(64), nullable=True),
        sa.Column("approved_budget_status", sa.String(16), nullable=False),
        sa.Column("fallback_service", sa.String(64), nullable=True),
        sa.Column("fallback_approval_status", sa.String(16), nullable=False),
        sa.Column("fallback_reference", sa.String(64), nullable=True),
        sa.Column("allowance_unit", sa.String(16), nullable=False),
        sa.Column("allowance_remaining", sa.Numeric(20, 8), nullable=True),
        sa.Column("allowance_limit", sa.Numeric(20, 8), nullable=True),
        sa.Column("usage_evidence", sa.String(24), nullable=False),
        sa.Column("input_tokens", sa.BigInteger(), nullable=True),
        sa.Column("output_tokens", sa.BigInteger(), nullable=True),
        sa.Column("enterprise_charge_usd", sa.Numeric(20, 8), nullable=True),
        sa.Column("charge_reference", sa.String(64), nullable=True),
        sa.Column("reporting_source", sa.String(24), nullable=False),
        sa.Column("tenant_id", sa.String(36), nullable=False),
        sa.Column("data_mode", sa.String(8), nullable=False),
        sa.Column("event_id", sa.String(36), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("producer", sa.String(64), nullable=False),
        sa.CheckConstraint(
            "(input_tokens IS NULL AND output_tokens IS NULL) OR (input_tokens IS NOT NULL AND output_tokens IS NOT NULL AND input_tokens >= 0 AND output_tokens >= 0)"
        ),
        sa.CheckConstraint("allowance_limit IS NULL OR allowance_limit >= 0"),
        sa.CheckConstraint(
            "allowance_remaining IS NULL OR allowance_limit IS NULL OR allowance_remaining <= allowance_limit"
        ),
        sa.CheckConstraint("allowance_remaining IS NULL OR allowance_remaining >= 0"),
        sa.CheckConstraint("enterprise_charge_usd IS NULL OR enterprise_charge_usd >= 0"),
        sa.PrimaryKeyConstraint("tenant_id", "data_mode", "event_id"),
    )
    op.create_index(
        "ix_governance_scope_time", "governance_observations", ["tenant_id", "data_mode", "occurred_at"]
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute((Path(__file__).resolve().parents[1] / "reporting_v2.sql").read_text())
    op.execute("UPDATE schema_metadata SET value='2' WHERE name='schema'")


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP VIEW IF EXISTS reporting.governance")
    op.drop_index("ix_governance_scope_time", table_name="governance_observations")
    op.drop_table("governance_observations")
    op.execute("UPDATE schema_metadata SET value='1' WHERE name='schema'")
