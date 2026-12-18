# START verification experiments

This directory accompanies the [original study archive](../START_Voice_Agents_Replication.zip?raw=true). The paper asks how much independent evidence a specific payment decision requires. The two transaction datasets test attribution under controlled information loss. The home collection policies, call charges and fee contract are simulated. The economic inputs are scenarios.

## Reproduce the results

Keep this directory beside the original ZIP. Use Linux or WSL with Python 3.12.16, assertions enabled and original LF line endings. The checks below use the Python standard library. Only the explicit fetch option contacts the data sources. From this directory run

~~~sh
python -B verify.py
python -B verify.py --fetch --populations
~~~

The first command is offline. It checks the files against SHA-256 digests, unpacks the study into a temporary directory, reconstructs rounded fees from the replay, validates disjoint exchanges, and compares the generated rankings, risk estimates, cost grid and threshold results with the supplied files. The second command also verifies all four public input files, recomputes the order and council results and replays both policies in each of 20 additional populations using three processes. The runner removes its temporary files on exit.

For an offline source run use `python -B verify.py --data /path/to/csvs --populations`. Place the following unmodified files in that one directory. Preserve byte order marks and line endings. Download raw bytes from the linked commits.

* [Olist datasets](https://github.com/olist/work-at-olist-data/tree/d9e49802f3e92d09ee94ab9ccc5e457f207a8959/datasets) supply `olist_order_items_dataset.csv`, `olist_order_payments_dataset.csv` and `olist_orders_dataset.csv`. Their hashes are in the study archive under `olist/audit.py`.
* [Leeds City Council, August 2022 release, cleaned by ODI Leeds](https://github.com/odileeds/council-spending-data/blob/791774c21f07d5388f88502fe9275abe3e3914a4/leeds/clean/2022-08.csv) supplies `2022-08.csv`. See [source credit, SHA-256 and inclusion rules](LEEDS.md).

The separate base simulation and sensitivity rebuild uses the dependencies in the original ZIP. Extract a fresh copy, install the pinned packages and run `python -B run.py --hashes --rebuild --populations --workers 3` inside START_Voice_Replication. Its README covers the additional source checks. The supplied ZIP has SHA-256 `a44b5cc7789427da882459d7ccf8d2e24fac95f1c4e84a58e4587ec1253b0e52`.

## Published transactions

We use the original labels both to derive the totals treated as trusted and to emulate accurate confirmations. The group totals, eligible participants, amounts and line identities are held fixed. These are tests of what can be inferred from partial records. They give no observed misbilling prevalence, seller payout, field audit cost or causal estimate of AI savings.

| Data and question | Groups | Ambiguous | Exact | Greedy | Largest disputed |
|---|---:|---:|---:|---:|---:|
| Olist seller labels given freight | 1,278 | 283 | 304 | 304 | 334 |
| Olist seller labels given price plus freight | 1,278 | 4 | 4 | 4 | 5 |
| Leeds unit labels | 478 | 45 | 67 | 67 | 102 |
| Leeds spending by unit and purpose | 478 | 23 | 32 | 32 | 58 |

Every method stops on agreement once no remaining rival changes the answer. Greedy maximizes the number of surviving rivals excluded by one confirmation. Largest chooses the highest amount still disputed. Both break ties by ascending line ID. For Olist, exhaustive subset search and a second dynamic program agree. A uniform choice among disputed items has exact expectation 139763/420 checks for freight. The separate 688 deliberately altered assignments in the original archive use fixed plans with equal budgets per assignment. For Leeds, the independent search verifies every group. The 16-line cap excludes 78 larger groups. Of the 35 checks saved when verifying spending, 28 come from groups where the totals already establish the answer.

In the separate Olist join experiment, the source audit compares order totals summed at their original keys with a deliberately duplicated join. The 185 balanced but inflated orders are a consequence of our query. See `olist/README.md` inside the archive.

Olist and A. Sionek, [Brazilian E-Commerce Public Dataset by Olist](https://doi.org/10.34740/KAGGLE/DSV/195341), 2018. Aggregate Olist derivatives are provided under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Council spending, © Leeds City Council, 2022. This information is licensed under the terms of the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). No raw external transactions are included in this directory.

## What qualifies as evidence for a fee

The submitted split assigns callbacks to the field partner and other calls to the platform. Positive charges, callback types, eligible parties and payer balances are trusted. The assignment rule itself is withheld. Independent records must identify the paid line and payer. An independently enforced rule with trusted call types would require no receipt checks. If balances, order links or confirmations cannot be trusted, these guarantees do not apply.

With no cross-bill constraints, confirmed F callback spending minus the entire U balance is a lower bound. Exchanging each unconfirmed callback with its disjoint initial calls attains it for any subset of F callback confirmations. Thus descending F fees maximize the guaranteed amount at a fixed count. The rule is optimal for these bills. The general problem can require exponential enumeration. The minimum concerns the path on which all responses agree. Discrepancies go to adjudication.

| Same USD 50 threshold | Confirmations if all agree |
|---|---:|
| Largest F fees first, proven minimum | 4,350 |
| F bill order | 4,610 |
| Median random F order, 1,000 permutations | 4,606 |
| All F callbacks, sufficient to certify the entire F bill | 4,886 |

The 8,965 checks for all labels on both bills answer a broader question. The strict-decrease plan of 3,658 checks proves a lower bound of USD 0.03. The random-order range 4,594 to 4,617 uses nearest ranks 25 and 975. These are descriptive order statistics for the fixed bill. The 20 additional simulations rerun both policies within each seed. They assess sensitivity to the simulated population.

## Sampling risk

Freeze the assignments before drawing. Values here are in integer cents. True U callback spending cannot exceed 45,512. If the saving is below 5,000, true F spending is at most 50,511, leaving at least 3,076 out of 53,587 cents misassigned. That exact amount is attainable by disjoint exchanges. The highest 136 fees cannot reach it, so at least 137 F callbacks must be wrong.

With accurate independent evidence, sampling by fee with replacement misses a fixed false claim with probability at most (50,511 / 53,587) raised to the number of draws. The first count below 1% is 78. For uniform sampling without replacement the corresponding ratio of binomial coefficients is C(4,749,n) / C(4,886,n), first below 1% at 160. AICPA describes [monetary unit sampling](https://doi.org/10.1002/9781119448617.ch6). Our bound uses the specific threshold and the worst feasible U balance. This is the probability of accepting a false claim conditional on its being false. It does not estimate how often submitted claims are false.

The sensitivity rows of `risks.csv` reduce the chance of detecting a wrong label on each fresh draw. A copied source can defeat every check, so independent errors cannot be assumed for repeated use of a faulty receipt. A risk ceiling per claim does not give the same ceiling across many claims. In `thresholds.csv` the minimum missing amount is raised to the next attainable subset sum if needed. Near the full claimed saving, replacement sampling can require more paid draws than an exact check of every F callback.

## Economic feasibility

The partner would otherwise pay every fee W. Suppose an invalid claim has probability pi. Accurate adjudication after any discrepancy prevents every unwarranted payment it identifies and honors every valid claim. A fixed all-inclusive charge B covers setup and adjudication. Each of n prepaid checks, including a repeated draw, costs c. Compared with paying unchecked, expected net benefit is bounded below by (1 − alpha) × pi × W − B − n × c. The bound is exact at zero risk. It excludes delay, liquidity, deterrence and downstream effects. Costs and invalid-claim rates are assumptions requiring field measurement.

For the USD 50 threshold, a USD 10 performance fee, pi of 10%, B of USD 0.50 and c of USD 0.001, the exact plan costs USD 4.85 and loses USD 3.85 in expectation. The 78-draw plan costs USD 0.578 and yields at least USD 0.412 in expectation under a 1% conditional risk cap. At USD 0.0001 per check, exact verification yields USD 0.065. The exact plan breaks even at USD 0.50 divided by 4,350 per check. If the entire variable expense is labor at USD 6 per hour, this leaves 0.069 seconds per exact check. The 78-draw plan has a conservative break-even ceiling of USD 0.49 divided by 78 per draw.

The 432 rows of `economics.csv` vary the fee, invalid-claim probability, fixed cost and cost per check across four plans. A ceiling of `none` means even free checks cannot guarantee a nonnegative net benefit at those inputs. A buyer can require certainty, accept a bounded risk, or decline a voluntary audit. The simulated callback decrease itself is not the amount recovered by auditing.

See the [field validation design](field_validation.md) for evidence requirements and the [supporting measurements](supporting_results.md) for service coverage, audit planning benchmarks and travel sensitivities.
