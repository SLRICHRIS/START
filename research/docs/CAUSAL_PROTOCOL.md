# START v0.6 | Causal identification protocol

## Unit and assignment

- **Unit of analysis:** simulated eligible customer journey (`journey_id`), including journeys with zero AI usage.
- **Randomized intervention:** `policy_assigned` ∈ {`baseline`, `efficient_ai`, `enhanced_ai`} before the simulated journey outcome.
- **Cluster:** `user_id` (83,918 unique users); one person may contribute multiple journeys and may be observed under different assigned policies.
- **Outcomes:** booked (primary), net contribution in INR per eligible journey (primary); fulfilled, retained at 30 days, contribution before AI (secondary).
- **Time window:** simulator-generated monthly dates, not historical operating periods of the example firms.
- **Estimand:** population average intent-to-treat contrast E[Y|assign policy]−E[Y|assign baseline], conditional on the synthetic randomization design, not a causal dose response to token spending.

## Estimation and uncertainty

Multivariable linear probability model for binary outcomes and OLS for contribution:

`Y_i = α + β_E I(policy_i=efficient) + β_H I(policy_i=enhanced) + platform + calendar_month + acquisition_channel + region + intent_score + complexity_score + supply_capacity_score + ε_i`

All covariates were set before policy assignment in the synthetic generating process. Standard errors use the CR1 cluster sandwich clustered on user:

`V_CR1 = (G/(G-1))*((N-1)/(N-K)) * (X'X)^(-1) [Σ_g (X_g' e_g)(X_g' e_g)'] (X'X)^(-1)`.

Inference uses t critical values with G−1 degrees of freedom. The primary family is two policy contrasts × two designated outcomes = four tests; Holm adjustment is reported. No single source from this testbed supports a real-world claim of causal conversion or ROI improvement.

## Robustness and pre-registered checks in this release

- Pre-assignment balance: standardized mean differences for intent, complexity and supply capacity; large imbalance would warn about assignment quality.
- Adjusted vs unadjusted point estimates to expose changes from stratification/precision controls.
- Leave-one-platform-out, weighting remaining platforms by their eligible simulated journeys; cross-platform sensitivity, *not* new cluster-robust significance testing.
- Enterprise subscription multiplier ∈ {0, .25, .5, .75, 1, 1.25}: hold all simulated outcomes and usage patterns fixed while recalculating accounting cost (not a random reassignment).
- Payer reconciliation and unknown external AI token treatment are non-negotiable engineering gates.

## What this design deliberately does not identify

1. *Per-token causal elasticity*. Actual token usage is influenced by task difficulty, model-routing policy, conversation length and customer effort; regressing conversion on token counts is confounded and may condition on a mediator/collider.
2. *Market-wide welfare*: no interference model for capacity/supply spillovers.
3. *Actual provider or enterprise cost*: all prices and payer contracts are synthetic.
4. *External AI attribution*: no reliable identity link or upstream token log for external ChatGPT referrals.
5. *Actual effectiveness of named enterprises*: fictional platform archetypes do not stand in for observed operating results.

## Deployment requirements for a future empirical protocol

Versioned assignment service with timestamp; authorization and consent for linking pseudonymous user IDs; logged entry eligibility before exposure; transparent model/token/cache and tariff versions; verified payer contracts and invoices; downstream outcomes with fixed maturity and censoring rules; capacity/market-level monitoring; pre-registered exclusion criteria and multiple testing family; privacy audit; and randomized clusters/switchbacks where marketplace interference is material.
