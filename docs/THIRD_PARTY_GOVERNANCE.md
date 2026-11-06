# Third-party AI usage and credit governance

START records how teams continue AI work when company-approved allowances run low or run out. A service can offer genuine model access while its own funding, data handling and company approval require separate evidence. A free offer alone establishes none of these facts.

This module records **one observed service use per event**. It accepts metadata from an authorized producer or self-report, not prompts, answers, files, credentials or browser history. START does not discover hidden browsing, independently authenticate a model label, approve a vendor, block requests, buy credits or route inference.

## Record the economics and the permission separately

| Field | Meaning |
|---|---|
| `team`, `service`, `access_route` | Pseudonymous team/service identifiers and direct API, third-party, consumer-chat or unknown route |
| `approval_status`, `approval_reference` | Approval as reported at the time of use; approved requires an external evidence ID |
| `funding_basis`, `funding_reference` | Reported mechanism: enterprise budget, site-funded trial, paid-user subsidy, advertising, partner funding, user's own API key or unknown |
| `claimed_provider`, `claimed_model`, `model_evidence` | Model claim and producer-supplied evidence class; never independently verified by START |
| `data_classification`, `data_review_status` | Data category and whether retention/training/deletion/access terms have been reviewed |
| `approved_budget_status` | State of the team's company-approved allowance: available, near limit, exhausted or unknown |
| `fallback_service`, `fallback_approval_status` | Candidate fallback and its reported approval; approval needs a reference |
| `allowance_unit`, `allowance_remaining`, `allowance_limit` | The used service's advertised allowance snapshot, explicitly in model tokens, site credits, requests or USD |
| `usage_evidence`, `input_tokens`, `output_tokens` | Actual reported usage, independently of the allowance unit; unreported means null counts |
| `enterprise_charge_usd`, `charge_reference` | Charge attributable to this observed use; explicit zero requires evidence; unknown stays null |
| `reporting_source` | Instrumented, self-reported or administrator-reported observation |

Funding classifications describe the available evidence, not a conclusion from a low price. For example, a promotional allowance may be paid from a site's marketing budget; this does not establish that the site sells data. A user's own API key can mean the interface is free while the user's provider account pays the inference bill. Do not submit a key to START.

All references are bounded identifiers pointing to evidence held in the organization's existing systems. They are producer claims and are not independently validated. Review evidence for current scope, data types, validity and expiry before operational use. Slug fields reject URLs and arbitrary prose to reduce accidental content collection.

**Site credits are not automatically model tokens.** Do not convert them without a documented mapping. START neither sums balances across repeated observations nor infers consumed tokens from a balance change. Token/request allowance counts must be whole numbers; site credits and USD can be fractional. A remaining balance cannot exceed its reported limit.

## API and SDK

`POST /v1/governance` uses an `ingest` credential, the existing atomic 1–100 event batches, immutable UUIDs, timestamp bounds, durable SDK outbox and committed-event stream. `GET /v1/analytics/governance` uses a `read` credential and the normal exclusive UTC reporting interval of at most 31 days. Tenant and live/demo mode always come from the credential.

Queue a service-use observation with the SDK:

```python
from datetime import UTC, datetime
from uuid import uuid4

# client is an already configured TelemetryClient with a scoped START credential.
client.enqueue("governance", {
    "event_id": str(uuid4()),
    "occurred_at": datetime.now(UTC).isoformat(),
    "team": "product-ops",
    "service": "unreviewed-trial-service",
    "access_route": "third_party",
    "approval_status": "pending",
    "approved_budget_status": "exhausted",
    "allowance_unit": "site_credits",
    "allowance_remaining": "10000",
    "allowance_limit": "10000",
    "reporting_source": "self_reported",
})
client.flush()
```

This record does not claim a real provider, known funding, actual token usage or a zero charge. Use the same event UUID for retransmission of that use. A new use receives a new UUID. Avoid collecting the same use under different identifiers or adding periodic balance-only snapshots as though they were uses.

## Metrics and decisions

The Power BI **Third-party usage and credit governance** page has a UTC observation-date slicer, a team slicer, observed-use counts, approval indicators, post-exhaustion external-use counts, fallback gaps, charge coverage, funding/model-evidence groups, and per-observation allowance/action details. The underlying `reporting.governance` view enforces the same tenant/mode database policies as the other facts.

- **Observed service uses:** submitted observations in the selected interval. This is not an estimate of all employee AI activity.
- **Unapproved uses:** explicitly reported `unapproved` status. Unknown and pending approval are distinct states and are not silently counted as approved or unapproved.
- **Sensitive unapproved uses:** explicitly unapproved observations classified confidential or restricted. This is a review indicator, not a confirmed breach or a monetary loss estimate.
- **External uses after exhaustion:** third-party or consumer-chat observations whose reported approved budget state was exhausted. This is an association. It does not prove that exhaustion caused the switch.
- **Exhausted without approved fallback:** exhausted observations without a reported approved fallback. This is a count of uses, not distinct teams or current budgets.
- **Usage/charge coverage:** observations with token counts or charge evidence divided by observed uses. An empty denominator is null/blank.
- **Known reported service charge:** sum only of supplied per-use charges. The API complete charge is null if any observed use lacks a charge, or if there are no observations. The report shows the known sum beside charge coverage.

The observation ledger is separate from inference tariff estimates and actual invoice facts. **Never add all three as independent costs.** The same economic activity can appear in multiple ledgers. A free trial can have a zero enterprise charge and nonzero usage; upstream supplier cost remains unknown unless independently supplied elsewhere.

Suggested actions prioritize service approval, then review of non-public or unknown data handling, then a request to use an approved fallback or to obtain budget. Near-limit observations suggest reviewing the budget. These are review prompts, not enforcement, automatic approval, or a statement that a service is safe. Fallback compatibility, availability and data suitability still require checking.

## Demonstrate and deploy

Run the existing `scripts/seed_demo.py` command with a demo credential. It now adds four clearly fictional governance observations. The seed still refuses live credentials and executes no paid model inference. `scripts/smoke_local.py` verifies delivery and the new aggregates over a real local HTTP server.

Before starting v1.1 against an existing database, run `start-admin migrate` with the migration identity. Revision `0002` adds an isolated table, RLS policies and a reporting view; revision `0001` stays frozen. Readiness requires schema version 2. Upgrade the API and Power BI project together after applying the migration. The standalone SQLite research archive is unchanged.

A decrease in measured API spending can be investigated alongside observed external use, but **START cannot conclude that spending has disappeared, savings were achieved, or unobserved activity is absent**. A study of whether credit exhaustion changes behaviour needs a defined observation population, coverage and an appropriate comparison design.

## Source background

These sources explain the underlying distinctions; they do not approve any specific third-party site:

- [OpenAI API data controls](https://developers.openai.com/api/docs/guides/your-data): provider-side data controls and third-party boundaries.
- [Anthropic API retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention): service-specific retention arrangements and exclusions for third-party integrations.
- [NCSC: The hidden risks of shadow AI](https://www.ncsc.gov.uk/blogs/the-hidden-risks-of-shadow-ai): visibility and governance risks of unapproved tools.
- [Hugging Face billing](https://huggingface.co/docs/inference-providers/pricing): routed billing versus using one's own provider key.

Provider offers and terms can change. Record dated internal evidence when assessing a real service.
