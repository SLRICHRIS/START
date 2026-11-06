# API quick reference

Send `Authorization: Bearer <scoped credential>` over HTTPS. The tenant and `live`/`demo` mode come from the credential and cannot be set in a payload. Every write body is `{"events": [...]}`, with 1–100 validated events and a default maximum request size of 1 MiB. The machine-readable [OpenAPI contract](api/openapi.json) is the field-level authority.

| Endpoint | Scope | Purpose |
|---|---|---|
| `POST /v1/journeys` | ingest | Register eligible journeys and optional pre-request policy labels |
| `POST /v1/telemetry` | ingest | Record one final usage record per inference attempt |
| `POST /v1/outcomes` | ingest | Record one final outcome per registered journey |
| `POST /v1/rates` | prices | Submit immutable, non-overlapping tariff intervals |
| `POST /v1/invoices` | finance | Submit distinct invoice lines |
| `POST /v1/governance` | ingest | Record one observed service use, funding/approval evidence and allowance context |
| `GET /v1/analytics/governance` | read | Observed-use indicators, coverage and the 50 most recent observations |
| `GET /v1/metadata` | read | Current scope and stakeholder funnels |
| `GET /v1/analytics/summary` | read | Usage, cost coverage and eligible-cohort outcomes |
| `GET /v1/analytics/stages` | read | Stage × stakeholder × payer aggregations |
| `GET /v1/stream` | read | Committed-event SSE stream, with `Last-Event-ID` replay |
| `GET /v1/metrics` | observe | Prometheus service metrics |

Use an immutable UUID `event_id` created before queuing an event. Retransmission of the same canonical payload returns `duplicates: 1`; using that ID for different content returns 409. A duplicate provider reference, final outcome or invoice line also returns 409. Every batch commits atomically. A write acknowledgement includes the latest scope cursor and data mode.

All timestamps require timezone offsets and are normalized to UTC. Ingest defaults to a 90-day historical window and rejects times more than five minutes in the future. Linked usage/outcomes require a registered journey in the same scope and cannot precede it. Analytics use a positive interval of at most 31 days and an exclusive upper timestamp.

Unknown provider usage has `usage_evidence: "unreported"` and null counts; it is not a zero-token request. Partial subset knowledge is allowed when input and output are known, but estimates require complete cache quantities and applicable rates. Provider result adapters extract metadata only. `provider_reported` indicates what the producer claims its provider returned; START does not cryptographically attest a remote provider response.

HTTP outcomes: 401 invalid/expired/revoked credential; 403 insufficient scope; 409 identity/reference conflict; 413 oversized body; 422 invalid event contract/window; 429 limit reached; 503 required dependency unavailable. Validation errors omit submitted values. The SDK retains events after failures; persistent conflicts require correction rather than blind retry.


Governance uses a separate observation ledger and does not inflate inference counts or invoices. See [governance definitions](THIRD_PARTY_GOVERNANCE.md) for evidence requirements, allowance units, budget/fallback states and interpretation limits.

In v1.2, successful writes have a strict `IngestAck` response: integer `accepted` and `duplicates` counts totaling 1–100, a nonnegative 64-bit integer `cursor`, and `data_mode` (`live` or `demo`). The SDK validates this response and the expected mode before deleting queued records. Actual body bytes are bounded and the total upload deadline defaults to 10 seconds (`START_BODY_TIMEOUT_SECONDS`); expired uploads return 408. Transient database connection/pool failures return 503 and Retry-After, with private error details omitted.
