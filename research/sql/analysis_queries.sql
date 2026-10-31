-- START v0.6 | Run against gold/start_causal_token_mart.sqlite
-- All records are SYNTHETIC; all USD tariffs and the ₹84/USD bridge are hypothetical.

-- Q1. Which funnel stage consumes the largest number of tokens, and which is most intensive?
SELECT stage, requests, all_tokens, ROUND(token_share_pct,2) AS share_pct,
       ROUND(tokens_per_request,1) AS tokens_per_call, ROUND(p95_tokens,1) AS p95_tokens,
       stage_entry_events, ROUND(requests_per_1000_stage_entries,2) AS requests_per_1000_entries
FROM stage_profile ORDER BY all_tokens DESC;

-- Q2. Multi-sided stakeholder / actor / beneficiary concentration.
SELECT platform_id, stakeholder_actor, economic_beneficiary, stage, requests, all_tokens,
       ROUND(tokens_per_request,1) tokens_per_request, ROUND(enterprise_metered_usd,5) enterprise_metered_usd
FROM stakeholder_stage_profile ORDER BY all_tokens DESC LIMIT 30;

-- Q3. Who bears inference costs? Do NOT add the enterprise fee to provider gross estimated costs.
SELECT payer_class, requests, all_tokens,
       ROUND(provider_estimated_cost_usd,3) AS provider_estimate_usd,
       ROUND(enterprise_metered_usd,3) AS enterprise_direct_usd,
       ROUND(vendor_burden_usd,3) AS vendor_usd,
       ROUND(partner_burden_usd,3) AS partner_usd,
       ROUND(enterprise_subscription_usd_aggregate_only,2) AS enterprise_fixed_usd
FROM payer_ledger ORDER BY all_tokens DESC;

-- Q4. Eligible-journey policy comparison, avoiding analysis conditioned on AI usage.
SELECT policy, eligible_journeys, booking_rate, fulfilment_rate, retention_rate,
       ROUND(avg_net_contribution_inr,2) AS net_inr_per_journey,
       ROUND(known_internal_tokens_per_eligible_journey,0) AS known_tokens_per_eligible,
       ROUND(enterprise_total_ai_cost_usd,2) AS enterprise_paid_usd
FROM policy_comparison WHERE platform_id='ALL' ORDER BY
CASE policy WHEN 'baseline' THEN 1 WHEN 'efficient_ai' THEN 2 ELSE 3 END;

-- Q5. Adjusted randomized-policy ITT, with user-clustered CR1 uncertainty.
SELECT metric, treatment, effect, ci95_low, ci95_high, cluster_se,
       p_value, holm_p_primary_family, n_user_clusters
FROM causal_policy_itt WHERE metric IN ('booked','net_contribution_inr')
ORDER BY metric,treatment;

-- Q6. Sensitivity to modeled enterprise monthly subscriptions only.
SELECT subscription_multiplier, policy, net_inr_per_eligible_journey,
       incremental_net_vs_baseline_inr, enterprise_cost_usd_total
FROM subscription_cost_sensitivity ORDER BY subscription_multiplier,policy;

-- Q7. Underlying simulation source and assumptions.
SELECT key,value FROM metadata ORDER BY key;
