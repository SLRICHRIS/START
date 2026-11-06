# Accounting and metric contract

Rate cards require a finite `valid_to` review/expiry boundary. This prevents an immutable open-ended row from blocking future tariff versions. A configured review boundary is not a claim that the provider's published price expires then. Historical and scheduled future tariff windows are accepted; ordinary event-age limits apply to telemetry, journeys, outcomes and invoices. When a known rate version expires without a reviewed successor, new usage remains unpriced.

The canonical stages are Discovery, Consideration, Booking, Fulfilment, Support and Retention. Stakeholder-specific steps preserve the five original START axes. A producer supplies both its canonical stage and its actual stakeholder step; the API validates step membership and does not infer a universal mapping between them.

| Quantity | Definition and boundary |
|---|---|
| Requests | One accepted inference event per actual call attempt; all statuses count |
| Known tokens | Input plus output when both are reported; missing usage is null |
| Cache tokens | Cached-read and cache-write subsets of normalized input |
| Reasoning tokens | A reported subset of output; never added to total output again |
| Usage coverage | Requests with input/output counts divided by all requests |
| Known estimated cost | Sum of individually priced requests; explicitly a partial total when coverage is incomplete |
| Complete estimated cost | Blank/null if any request in the selected scope is unpriced |
| Pricing coverage | Requests with an applicable tariff estimate divided by all requests |
| Booking rate | Reported booked journeys divided by all registered eligible journeys in the selected cohort |
| Outcome coverage | Journeys with one final outcome divided by all registered eligible journeys |
| Invoice amount | Producer-reported invoice line amount; separate from tariff estimates |
| Reported paid amount | Invoice lines marked paid by the finance producer; not independent settlement verification |
| Reported pre-AI contribution | Reported revenue minus reported non-AI variable cost among journeys with final outcomes |
| Cohort metered cost | All linked enterprise-metered requests for the selected journey cohort; blank if any are unpriced |
| Cohort contribution before fixed fees | Pre-AI contribution minus complete cohort metered cost, only at 100% outcome coverage; excludes subscriptions and unallocated overhead |

Cost estimation uses USD and exact decimal arithmetic in the API/database:

`((input - cached_read - cache_write) × input_rate + cached_read × cached_rate + cache_write × write_rate + output × output_rate) / 1,000,000`

All four rate types are per million tokens. A positive cache-write count without a cache-write rate is unpriced. Missing cache quantities prevent an estimate. Price matching uses provider, reported model, service tier and the event-time interval `[valid_from, valid_to)`. Rate versions are immutable and cannot overlap. New rate cards do not silently reprice old events. Unknown quantities are not manufactured to obtain a dollar figure. SQL stores 10 decimal places; Power BI displays numeric aggregates and does not replace the exact ledger.

The OpenAI adapter normalizes reported Responses/Chat Completions usage. The Anthropic adapter adds uncached, cache-read and cache-creation input quantities because its ordinary `input_tokens` field excludes cache quantities; it leaves the separate reasoning subset unknown when no such counter is available.

The report's Date filter selects usage dates for resource metrics and registration cohorts for journey outcomes. A Stage filter changes usage, while outcome denominators remain the registered cohort. Policy-arm comparisons are descriptive. Neither a policy label nor a spend/outcome correlation establishes randomized assignment, causal token effects, avoided cost or incremental ROI. The earlier randomized synthetic experiments remain under `research/` with their own protocol.

In the API, a summary's upper timestamp is exclusive. Its journey outcomes are measured as of that timestamp. In the report, cohort outcomes are the final records available at query time. Report totals and historical API snapshots can therefore differ when later outcomes arrive.


## Third-party service observations

The sixth report page uses a separate observed-use population, filtered by UTC observation date and team. Service-use counts are not added to inference requests; allowance balances are non-additive snapshots. Approval, funding, token evidence, charge coverage and post-exhaustion associations are defined in [Third-party AI usage and credit governance](THIRD_PARTY_GOVERNANCE.md). No all-employee coverage or causal budget effect is asserted.
