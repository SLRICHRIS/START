from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Slug = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.:-]*$", min_length=1, max_length=64)]
ModelName = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.:/-]*$", max_length=128)]
Count = Annotated[int, Field(strict=True, ge=0, le=1_000_000_000)]
Money = Annotated[Decimal, Field(ge=0, le=1_000_000_000, max_digits=20, decimal_places=8)]
Stage = Literal["Discovery", "Consideration", "Booking", "Fulfilment", "Support", "Retention"]
Actor = Literal[
    "patient",
    "doctor",
    "phlebotomist",
    "laboratory",
    "corporate_group",
    "customer",
    "operator",
    "platform",
    "partner",
    "unknown",
]
Payer = Literal[
    "enterprise_metered",
    "enterprise_subscription",
    "vendor_funded",
    "partner_funded",
    "consumer_funded",
    "unknown",
]
STEPS = {
    "patient": ["Discovery", "Booking", "Collection", "Report", "Retention"],
    "doctor": ["Onboarding", "Activation", "Referral", "Report review", "Repeat referral"],
    "phlebotomist": ["Onboarding", "Availability", "Assignment", "Collection", "Handoff"],
    "laboratory": ["Order receipt", "Sample acceptance", "Processing", "Validation", "Report release"],
    "corporate_group": ["Enquiry", "Package selection", "Group confirmation", "Fulfilment", "Renewal"],
}


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class IngestAck(Contract):
    accepted: Annotated[int, Field(strict=True, ge=0, le=100)]
    duplicates: Annotated[int, Field(strict=True, ge=0, le=100)]
    cursor: Annotated[int, Field(strict=True, ge=0, le=9223372036854775807)]
    data_mode: Literal["live", "demo"]

    @model_validator(mode="after")
    def reconciles(self):
        if not 1 <= self.accepted + self.duplicates <= 100:
            raise ValueError("Acknowledged batch size must be 1..100")
        return self


class Event(Contract):
    event_id: UUID
    occurred_at: datetime

    @field_validator("occurred_at")
    @classmethod
    def aware(cls, v):
        if v.tzinfo is None:
            raise ValueError("A timezone offset is required")
        return v.astimezone(UTC)


class JourneyEvent(Event):
    journey_id: UUID
    platform: Slug
    stakeholder: Actor
    policy_arm: Literal["unassigned", "baseline", "ai_assist"] = "unassigned"
    experiment_id: Slug | None = None

    @model_validator(mode="after")
    def assignment(self):
        if self.policy_arm != "unassigned" and self.experiment_id is None:
            raise ValueError("Assigned policies require an experiment identifier")
        return self


class UsageEvent(Event):
    journey_id: UUID | None = None
    platform: Slug
    stakeholder: Actor
    stakeholder_step: Annotated[str, Field(min_length=1, max_length=40)]
    stage: Stage
    payer: Payer = "unknown"
    beneficiary: Actor = "unknown"
    provider: Slug
    model: ModelName
    service_tier: Slug = "standard"
    provider_request_id: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.:/-]+$", max_length=128)] | None = None
    status: Literal["success", "error", "incomplete"]
    usage_evidence: Literal["provider_reported", "producer_reported", "unreported"]
    input_tokens: Count | None = None
    output_tokens: Count | None = None
    cached_input_tokens: Count | None = None
    cache_write_tokens: Count | None = None
    reasoning_output_tokens: Count | None = None
    latency_ms: Annotated[int, Field(strict=True, ge=0, le=86_400_000)]

    @model_validator(mode="after")
    def components(self):
        if self.stakeholder in STEPS and self.stakeholder_step not in STEPS[self.stakeholder]:
            raise ValueError("Step does not belong to this stakeholder funnel")
        vals = [
            self.input_tokens,
            self.output_tokens,
            self.cached_input_tokens,
            self.cache_write_tokens,
            self.reasoning_output_tokens,
        ]
        if (self.input_tokens is None) != (self.output_tokens is None):
            raise ValueError("Input and output must both be present or both be null")
        if self.input_tokens is None and any(v is not None for v in vals):
            raise ValueError("Subsets require input and output counts")
        if self.usage_evidence == "unreported" and any(v is not None for v in vals):
            raise ValueError("Unreported usage must use null counts")
        if self.usage_evidence != "unreported" and self.input_tokens is None:
            raise ValueError("Reported usage requires token components")
        if self.input_tokens is not None:
            if (self.cached_input_tokens or 0) + (self.cache_write_tokens or 0) > self.input_tokens:
                raise ValueError("Cache subsets exceed input tokens")
            if self.reasoning_output_tokens is not None and self.reasoning_output_tokens > self.output_tokens:
                raise ValueError("Reasoning is a subset of output tokens")
        return self


class RateEvent(Event):
    provider: Slug
    model: ModelName
    service_tier: Slug = "standard"
    valid_to: datetime
    input_per_million_usd: Money
    cached_per_million_usd: Money
    cache_write_per_million_usd: Money | None = None
    output_per_million_usd: Money
    source_reference: Annotated[str, Field(min_length=1, max_length=200)]

    @field_validator("valid_to")
    @classmethod
    def aware_end(cls, v):
        return Event.aware(v)

    @model_validator(mode="after")
    def window(self):
        if self.valid_to <= self.occurred_at:
            raise ValueError("Rate interval must have positive duration")
        return self


class OutcomeEvent(Event):
    journey_id: UUID
    booked: bool
    fulfilled: bool
    retained: bool
    resolved: bool | None = None
    revenue_usd: Money = Decimal("0")
    non_ai_variable_cost_usd: Money = Decimal("0")

    @model_validator(mode="after")
    def milestones(self):
        if (self.fulfilled or self.retained) and not self.booked:
            raise ValueError("Fulfilment or retention requires booking")
        if self.retained and not self.fulfilled:
            raise ValueError("Retention requires fulfilment")
        return self


class InvoiceEvent(Event):
    invoice_reference: Slug
    line_reference: Slug
    provider: Slug
    payer: Payer
    period_start: datetime
    period_end: datetime
    amount_usd: Money
    settlement: Literal["incurred", "paid"]

    @field_validator("period_start", "period_end")
    @classmethod
    def aware_period(cls, v):
        return Event.aware(v)

    @model_validator(mode="after")
    def period(self):
        if self.period_end <= self.period_start:
            raise ValueError("Invoice period must have positive duration")
        return self


class UsageBatch(Contract):
    events: list[UsageEvent] = Field(min_length=1, max_length=100)


class JourneyBatch(Contract):
    events: list[JourneyEvent] = Field(min_length=1, max_length=100)


class OutcomeBatch(Contract):
    events: list[OutcomeEvent] = Field(min_length=1, max_length=100)


class RateBatch(Contract):
    events: list[RateEvent] = Field(min_length=1, max_length=100)


class InvoiceBatch(Contract):
    events: list[InvoiceEvent] = Field(min_length=1, max_length=100)


class GovernanceEvent(Event):
    """One observed service use. References identify evidence held outside START."""

    team: Slug
    service: Slug
    access_route: Literal["direct_api", "third_party", "consumer_chat", "unknown"] = "unknown"
    approval_status: Literal["approved", "unapproved", "pending", "unknown"] = "unknown"
    approval_reference: Slug | None = None
    funding_basis: Literal[
        "enterprise_budget",
        "site_funded_trial",
        "paid_user_subsidy",
        "advertiser_funded",
        "partner_funded",
        "user_api_key",
        "unknown",
    ] = "unknown"
    funding_reference: Slug | None = None
    claimed_provider: Slug | None = None
    claimed_model: ModelName | None = None
    model_evidence: Literal["unverified", "documented", "provider_reported"] = "unverified"
    model_reference: Slug | None = None
    data_classification: Literal["public", "internal", "confidential", "restricted", "unknown"] = "unknown"
    data_review_status: Literal["reviewed", "not_reviewed", "unknown"] = "unknown"
    data_review_reference: Slug | None = None
    approved_budget_status: Literal["available", "near_limit", "exhausted", "unknown"] = "unknown"
    fallback_service: Slug | None = None
    fallback_approval_status: Literal["approved", "unapproved", "pending", "unknown"] = "unknown"
    fallback_reference: Slug | None = None
    allowance_unit: Literal["tokens", "site_credits", "requests", "usd", "unknown"] = "unknown"
    allowance_remaining: Money | None = None
    allowance_limit: Money | None = None
    usage_evidence: Literal["provider_reported", "producer_reported", "unreported"] = "unreported"
    input_tokens: Count | None = None
    output_tokens: Count | None = None
    enterprise_charge_usd: Money | None = None
    charge_reference: Slug | None = None
    reporting_source: Literal["instrumented", "self_reported", "admin_reported"] = "self_reported"

    @model_validator(mode="after")
    def evidence_and_units(self):
        requirements = [
            (self.approval_status == "approved", self.approval_reference, "Approval"),
            (self.funding_basis != "unknown", self.funding_reference, "Funding"),
            (self.model_evidence != "unverified", self.model_reference, "Model"),
            (self.data_review_status == "reviewed", self.data_review_reference, "Data review"),
            (self.fallback_approval_status == "approved", self.fallback_reference, "Fallback approval"),
            (self.enterprise_charge_usd is not None, self.charge_reference, "Charge"),
        ]
        for required, reference, label in requirements:
            if required and reference is None:
                raise ValueError(label + " requires an evidence reference")
        if (self.claimed_provider is None) != (self.claimed_model is None):
            raise ValueError("Claimed provider and model must both be supplied or both omitted")
        if self.model_evidence != "unverified" and self.claimed_model is None:
            raise ValueError("Model evidence requires a claimed provider and model")
        if self.fallback_service is None and self.fallback_approval_status != "unknown":
            raise ValueError("Fallback approval requires a fallback service")
        quantities = [self.allowance_remaining, self.allowance_limit]
        if self.allowance_unit == "unknown" and any(v is not None for v in quantities):
            raise ValueError("Allowance quantities require an explicit unit")
        if self.allowance_unit in {"tokens", "requests"} and any(
            v is not None and v != v.to_integral_value() for v in quantities
        ):
            raise ValueError("Token and request allowances require whole counts")
        if all(v is not None for v in quantities) and self.allowance_remaining > self.allowance_limit:
            raise ValueError("Remaining allowance exceeds its limit")
        if (self.input_tokens is None) != (self.output_tokens is None):
            raise ValueError("Input and output tokens must both be supplied or both null")
        if (self.usage_evidence == "unreported") != (self.input_tokens is None):
            raise ValueError("Usage evidence must match the presence of actual token counts")
        return self


class GovernanceBatch(Contract):
    events: list[GovernanceEvent] = Field(min_length=1, max_length=100)
