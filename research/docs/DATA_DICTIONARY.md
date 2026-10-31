# START v0.6 | Key semantics and grains

| Concept | Meaning | Caveat |
|---|---|---|
| `eligible_journeys` | All synthetic eligible journeys assigned to a policy | Do not restrict denominator to AI users |
| `distinct_journeys` | Distinct journeys with at least one API request in a group | Cannot sum safely over overlapping stages |
| `requests` | Number of synthetic API calls | A single conversation can contain multiple requests |
| `all_tokens` | `input_tokens_total + output_tokens_total` | Cached input is a SUBSET of input, reasoning is a SUBSET of output |
| `cached_input_tokens` | Input tokens billed on cached-input tariff class | Do not add again to total input |
| `stage_entry_events` | Recorded entry-stage counts in the simulator | `requests_per_1000_stage_entries` is a descriptive ratio, not conversion |
| `tokens_per_request` | Group total tokens / total API calls | Distinct from per eligible journey |
| `p50_tokens`, `p90_tokens`, `p95_tokens` | Exact linear-interpolated request-level token percentiles | Not weighted by customer value |
| `provider_estimated_cost_usd` | Simulated provider-like resource charge, summed over all payers | Not a provider invoice |
| `enterprise_metered_usd` | Simulated direct enterprise API usage cost | Excludes subscription fees |
| `vendor_burden_usd` | Simulated inference burden absorbed by vendor | Excludes separate enterprise subscription |
| `partner_burden_usd` | Simulated partner-sponsored usage | Partner is not assumed to be customer |
| `enterprise_subscription_usd_aggregate_only` | All simulated platform-month fixed subscription fees | Never add to provider gross estimate as if same cost stream |
| `economic_beneficiary` | Simulated convention for which stakeholder may benefit | Does not establish welfare distribution |
| `net_contribution_inr` | Margins after enterprise-paid direct + allocated subscription cost | Using fictional 84 INR/USD factor |
| `effect` | Adjusted synthetic policy ITT contrast vs baseline | No inference on per-token causality |
| `cluster_se` | CR1 user-clustered standard error | Independent clusters assumed for this variance formula |
| `holm_p_primary_family` | Holm-adjusted p-value across two policy arms × two primary outcomes | Blank for secondary outcomes |
| `evidence_status` | `SIMULATED` or `SIMULATED_PLANTED_POLICY_EFFECT` | No real company data |

Primary keys/grains for mart tables are in README.md. `policy_comparison` includes both platform-specific rows and `platform_id=ALL`; summing across all rows would double-count. Filter one scope at a time. Likewise all synthetic requests belong to a linked journey, and in this release no external referrer upstream token logs are available.
