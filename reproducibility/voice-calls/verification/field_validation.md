# From simulated fees to an enterprise trial

The public data exercises measure identification under a stated information model. The following design would test the economic assumptions with a provider. No enterprise trial was conducted.

## Minimum records

| Source | Fields required | Check before using |
|---|---|---|
| Service system | Pseudonymous order ID, visit ID, first booking or rebooking, team, outcome and deadline | Include orders that received no call, failed orders and rework |
| Voice and carrier statements | Bill ID, stable charge ID, linked visit, component, billable duration, currency, tariff, rounding, credits | Reconcile at the original charge key before joining to visits |
| Separate settlement record | Account, paid amount, settlement date, payer, stable charge link or trusted subtotal | Confirm independent origin and eligibility of each payer |
| Contract | Comparison periods, threshold, separate performance fee, decision rule, risk tolerance and dispute process | Freeze these terms and the bills before requesting checks |
| Audit operations | Staff seconds, API fees, retries, setup effort, elapsed time to settlement and exception costs | Measure acquisition and investigation separately from solver time |

Do not use patient identifiers, recordings, addresses or transcripts for this attribution test. If a trusted settlement rule already determines every payer, use that rule. If there is no independent evidence, report the unresolved range. If balances or callback flags are unreliable, reconcile them before interpreting a receipt count. Credits, bundles, refunds and shared constraints require an explicit treatment before applying a positive-line proof.

## Paired comparison

1. Freeze the eligible claim population before observing the results. Draw a representative set of contracts or billing periods, including zero-savings cases. Keep an independent adjudicator blind to the screening method.
2. Establish reference decisions from complete settlement evidence for the selected claims. Adjudicate a probability sample of claims that pass screening as well as discrepancies. If only a sample receives full review, retain inclusion probabilities for estimation. An audit of flagged cases alone cannot estimate the invalid-claim rate.
3. On the same fixed records compare exact selection, greedy, largest disputed charge, bill order and random order under one stopping rule. Count total confirmations, unsuccessful requests, elapsed time, staff effort and all external charges. Measure discrepancies separately. Run statistical screening only where the contract permits it.
4. Compare the change in incorrectly paid fees with all incremental verification costs, including the cost of legitimate disputes. For each billing period report uncertainty at the contract or team level. Measure source dependence, missing responses and selection bias. Use observed expense and recovery on each claim when fees and costs vary together.
5. Keep operational effectiveness separate. To estimate the causal effect of calling more customers, assign rollout by team, check interference, follow all starts, and reconcile total service costs and eligible outcomes under each policy. A receipt audit alone cannot establish the effect of the calling policy.

The illustrative formula assumes the partner pays by default, a fixed inclusive overhead, prepaid draws and accurate adjudication. A different default, delayed payment, changing per-check costs or correlated receipt errors require a different calculation. Even a positive expected return cannot substitute for evidence required by a contract.
