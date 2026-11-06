from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow():
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class APIKey(Base):
    __tablename__ = "api_keys"
    id: Mapped[str] = mapped_column(String(24), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    producer: Mapped[str] = mapped_column(String(64))
    data_mode: Mapped[str] = mapped_column(String(8))
    scopes: Mapped[list] = mapped_column(JSON)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReportingPrincipal(Base):
    __tablename__ = "reporting_principals"
    role_name: Mapped[str] = mapped_column(String(63), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36))
    data_mode: Mapped[str] = mapped_column(String(8))


class ScopedEvent:
    tenant_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    data_mode: Mapped[str] = mapped_column(String(8), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    payload_hash: Mapped[str] = mapped_column(String(64))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    producer: Mapped[str] = mapped_column(String(64))


class Journey(ScopedEvent, Base):
    __tablename__ = "journeys"
    journey_id: Mapped[str] = mapped_column(String(36))
    platform: Mapped[str] = mapped_column(String(64))
    stakeholder: Mapped[str] = mapped_column(String(32))
    policy_arm: Mapped[str] = mapped_column(String(16))
    experiment_id: Mapped[str | None] = mapped_column(String(64))
    __table_args__ = (
        UniqueConstraint("tenant_id", "data_mode", "journey_id"),
        Index("ix_journeys_scope_time", "tenant_id", "data_mode", "occurred_at"),
    )


class RateCard(ScopedEvent, Base):
    __tablename__ = "rate_cards"
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(128))
    service_tier: Mapped[str] = mapped_column(String(32))
    valid_to: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    input_per_million_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    cached_per_million_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    cache_write_per_million_usd: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    output_per_million_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    source_reference: Mapped[str] = mapped_column(String(200))
    __table_args__ = (
        CheckConstraint(
            "input_per_million_usd >= 0 AND cached_per_million_usd >= 0 AND output_per_million_usd >= 0"
        ),
        CheckConstraint("cache_write_per_million_usd IS NULL OR cache_write_per_million_usd >= 0"),
        CheckConstraint("valid_to > occurred_at"),
        Index(
            "ix_rates_lookup", "tenant_id", "data_mode", "provider", "model", "service_tier", "occurred_at"
        ),
    )


class Inference(ScopedEvent, Base):
    __tablename__ = "inference_events"
    journey_id: Mapped[str | None] = mapped_column(String(36))
    platform: Mapped[str] = mapped_column(String(64))
    stakeholder: Mapped[str] = mapped_column(String(32))
    stakeholder_step: Mapped[str] = mapped_column(String(40))
    stage: Mapped[str] = mapped_column(String(24))
    payer: Mapped[str] = mapped_column(String(32))
    beneficiary: Mapped[str] = mapped_column(String(32))
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(128))
    service_tier: Mapped[str] = mapped_column(String(32))
    provider_request_id: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(16))
    usage_evidence: Mapped[str] = mapped_column(String(24))
    input_tokens: Mapped[int | None] = mapped_column(BigInteger)
    output_tokens: Mapped[int | None] = mapped_column(BigInteger)
    cached_input_tokens: Mapped[int | None] = mapped_column(BigInteger)
    cache_write_tokens: Mapped[int | None] = mapped_column(BigInteger)
    reasoning_output_tokens: Mapped[int | None] = mapped_column(BigInteger)
    latency_ms: Mapped[int] = mapped_column(Integer)
    rate_card_id: Mapped[str | None] = mapped_column(String(36))
    estimated_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(24, 10))
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "data_mode", "journey_id"],
            ["journeys.tenant_id", "journeys.data_mode", "journeys.journey_id"],
        ),
        UniqueConstraint("tenant_id", "data_mode", "provider", "provider_request_id"),
        CheckConstraint("latency_ms >= 0"),
        CheckConstraint(
            "(input_tokens IS NULL AND output_tokens IS NULL AND cached_input_tokens IS NULL AND cache_write_tokens IS NULL AND reasoning_output_tokens IS NULL) OR (input_tokens IS NOT NULL AND output_tokens IS NOT NULL AND input_tokens >= 0 AND output_tokens >= 0 AND (cached_input_tokens IS NULL OR cached_input_tokens >= 0) AND (cache_write_tokens IS NULL OR cache_write_tokens >= 0) AND COALESCE(cached_input_tokens,0) + COALESCE(cache_write_tokens,0) <= input_tokens AND (reasoning_output_tokens IS NULL OR (reasoning_output_tokens >= 0 AND reasoning_output_tokens <= output_tokens)))"
        ),
        Index("ix_inference_scope_time", "tenant_id", "data_mode", "occurred_at"),
        Index("ix_inference_scope_stage", "tenant_id", "data_mode", "stage", "occurred_at"),
    )


class Outcome(ScopedEvent, Base):
    __tablename__ = "outcome_events"
    journey_id: Mapped[str] = mapped_column(String(36))
    booked: Mapped[bool] = mapped_column(Boolean)
    fulfilled: Mapped[bool] = mapped_column(Boolean)
    retained: Mapped[bool] = mapped_column(Boolean)
    resolved: Mapped[bool | None] = mapped_column(Boolean)
    revenue_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    non_ai_variable_cost_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "data_mode", "journey_id"],
            ["journeys.tenant_id", "journeys.data_mode", "journeys.journey_id"],
        ),
        UniqueConstraint("tenant_id", "data_mode", "journey_id"),
        CheckConstraint("revenue_usd >= 0 AND non_ai_variable_cost_usd >= 0"),
        Index("ix_outcome_scope_time", "tenant_id", "data_mode", "occurred_at"),
    )


class Invoice(ScopedEvent, Base):
    __tablename__ = "invoice_lines"
    invoice_reference: Mapped[str] = mapped_column(String(128))
    line_reference: Mapped[str] = mapped_column(String(128))
    provider: Mapped[str] = mapped_column(String(32))
    payer: Mapped[str] = mapped_column(String(32))
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    amount_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    settlement: Mapped[str] = mapped_column(String(16))
    __table_args__ = (
        UniqueConstraint("tenant_id", "data_mode", "provider", "invoice_reference", "line_reference"),
        CheckConstraint("amount_usd >= 0 AND period_end > period_start"),
    )


class Outbox(Base):
    __tablename__ = "event_outbox"
    sequence: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    tenant_id: Mapped[str] = mapped_column(String(36))
    data_mode: Mapped[str] = mapped_column(String(8))
    event_id: Mapped[str] = mapped_column(String(36))
    kind: Mapped[str] = mapped_column(String(16))
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (Index("ix_outbox_scope_seq", "tenant_id", "data_mode", "sequence"),)


class SchemaVersion(Base):
    __tablename__ = "schema_metadata"
    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class GovernanceObservation(ScopedEvent, Base):
    __tablename__ = "governance_observations"
    team: Mapped[str] = mapped_column(String(64))
    service: Mapped[str] = mapped_column(String(64))
    access_route: Mapped[str] = mapped_column(String(24))
    approval_status: Mapped[str] = mapped_column(String(16))
    approval_reference: Mapped[str | None] = mapped_column(String(64))
    funding_basis: Mapped[str] = mapped_column(String(32))
    funding_reference: Mapped[str | None] = mapped_column(String(64))
    claimed_provider: Mapped[str | None] = mapped_column(String(64))
    claimed_model: Mapped[str | None] = mapped_column(String(128))
    model_evidence: Mapped[str] = mapped_column(String(24))
    model_reference: Mapped[str | None] = mapped_column(String(64))
    data_classification: Mapped[str] = mapped_column(String(16))
    data_review_status: Mapped[str] = mapped_column(String(16))
    data_review_reference: Mapped[str | None] = mapped_column(String(64))
    approved_budget_status: Mapped[str] = mapped_column(String(16))
    fallback_service: Mapped[str | None] = mapped_column(String(64))
    fallback_approval_status: Mapped[str] = mapped_column(String(16))
    fallback_reference: Mapped[str | None] = mapped_column(String(64))
    allowance_unit: Mapped[str] = mapped_column(String(16))
    allowance_remaining: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    allowance_limit: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    usage_evidence: Mapped[str] = mapped_column(String(24))
    input_tokens: Mapped[int | None] = mapped_column(BigInteger)
    output_tokens: Mapped[int | None] = mapped_column(BigInteger)
    enterprise_charge_usd: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    charge_reference: Mapped[str | None] = mapped_column(String(64))
    reporting_source: Mapped[str] = mapped_column(String(24))
    __table_args__ = (
        CheckConstraint("allowance_remaining IS NULL OR allowance_remaining >= 0"),
        CheckConstraint("allowance_limit IS NULL OR allowance_limit >= 0"),
        CheckConstraint(
            "allowance_remaining IS NULL OR allowance_limit IS NULL OR allowance_remaining <= allowance_limit"
        ),
        CheckConstraint("enterprise_charge_usd IS NULL OR enterprise_charge_usd >= 0"),
        CheckConstraint(
            "(input_tokens IS NULL AND output_tokens IS NULL) OR (input_tokens IS NOT NULL AND output_tokens IS NOT NULL AND input_tokens >= 0 AND output_tokens >= 0)"
        ),
        Index("ix_governance_scope_time", "tenant_id", "data_mode", "occurred_at"),
    )
