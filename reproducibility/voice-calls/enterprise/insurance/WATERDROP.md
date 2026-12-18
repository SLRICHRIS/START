# Real voice sales calls and an aggregate audit experiment

## Sources and reproducibility

L. Liao et al., [Generative AI as backup production under labor constraints. System-level gains despite inferior task performance](https://doi.org/10.1093/pnasnexus/pgag371), PNAS Nexus 5(12), pgag371, 2026. The [authors' public replication repository](https://github.com/holyfantasticyc/generative-ai-agent-holiday-production-replication/tree/8ecf0d519cddf801e324ce2de78c225ffc2e272a) contains execution logs from the company's restricted computing environment. The paper cites [the archive on Zenodo](https://doi.org/10.5281/zenodo.20571813). The code and documentation carry the authors' MIT license. Waterdrop's call-level records remain proprietary. We use only published aggregate statistics. Our calculations require no access to customer records or the original regression software.

Use Python 3.10 or later with assertions enabled. The first command downloads two public text logs to memory. For the offline alternative, put the unmodified files in a directory called logs under a local source root.

~~~sh
python -B waterdrop.py > reproduced.json
python -B waterdrop.py /path/to/source/root > reproduced.json
python -c "import json; assert json.load(open('reproduced.json')) == json.load(open('waterdrop.json'))"
~~~

The script verifies the following SHA-256 digests before reading the statistics. The paths and line numbers refer to commit 8ecf0d519cddf801e324ce2de78c225ffc2e272a.

* [Table A.1 log, lines 60–61 and 96–97](https://github.com/holyfantasticyc/generative-ai-agent-holiday-production-replication/blob/8ecf0d519cddf801e324ce2de78c225ffc2e272a/logs/tableA1_summary_statistics.log#L60-L97) supplies the connected sample size, the number of calls with sales, the mean refund indicator and the pooled mean duration. SHA-256 `a6d378dcb198c60d5e2439760a496af6c1485e1ddf4f43905b95514c251f6e4c`.
* [Table A.3 log, lines 94–152 and 309–327](https://github.com/holyfantasticyc/generative-ai-agent-holiday-production-replication/blob/8ecf0d519cddf801e324ce2de78c225ffc2e272a/logs/tableA3_robust_notcontrols.log#L94-L327) supplies unadjusted regressions with a constant and a single binary AI indicator. SHA-256 `6c81288e9b018c12f1661878614513bc57d3f50728d984dcbf93bf5fc4e2f856`.

## What the enterprise evidence establishes

On 21 weekend and holiday dates between July 28 and October 20, 2024, the platform routed interrupted insurance purchases to available staff first. A generative voice agent based on ChatGLM-7B handled overflow independently. The researchers restricted analysis to connected calls with the first call initiated within ten minutes of lead creation and duration between 11 seconds and one hour. We use the complete 42,537-call analysis sample, including longer calls omitted from the paper's shorter-duration histograms. Assignment depended on staff availability and congestion. All contrasts below are descriptive.

The [source README](https://github.com/holyfantasticyc/generative-ai-agent-holiday-production-replication/blob/8ecf0d519cddf801e324ce2de78c225ffc2e272a/README.md) defines bridge duration as talk time. One successful call can generate multiple insurance transactions. A refund flag means at least one transaction from that call was refunded within one month. Our stricter outcome is a call with a sale and no such refund. Individual transaction counts, the value refunded and later changes fall outside this outcome.

For unweighted regression on an intercept and a binary indicator, the intercept equals the staff mean. The slope equals the AI mean minus the staff mean. We use the unadjusted coefficients from Table A.3. Adjusted estimates in the source article answer a different question. The script enumerates integer counts matching the pooled totals and both reported coefficients within half a unit of the last displayed digit. For refunds, Table A.1 reports a mean of 0.1760956 over 1,255 calls. Only 221 refund-flagged calls fit that rounding interval. Table A.3 also logs 221 nonzero changes when converting the indicator to percentages. Only one group split fits each set of aggregate rates.

| Quantity | AI | Staff |
|---|---:|---:|
| Eligible connected calls | 15,224 | 27,313 |
| Calls with at least one sale | 288 | 967 |
| Sale calls with at least one refund within one month | 55 | 166 |
| Sale calls with no such refund | 233 | 801 |
| Seconds per eligible connected call | 89.72 | 119.31 |
| All eligible talk minutes per sale call | 79.05 | 56.17 |
| All eligible talk minutes per sale call with no refund | 97.71 | 67.81 |

We multiply the mean duration by the full number of calls for each group and divide by 60 and the relevant outcome count. The numerator includes talk time on calls with no sale. Each displayed value is unchanged across the rounding intervals for the source coefficients. These intervals concern publication precision only. They are not confidence intervals. We cannot check the private source rows or identify the causal effect of changing the assignment rule.

## Controlled loss of the link between agent type and refunds

The following is our constructed verification exercise. It does not describe a billing practice, a dispute or an audit conducted by the company. The groups refer to who handled the call. Payer identities, labor overhead, per-minute prices and settlement evidence are unobserved. A submitted list specifies an agent type on each refund flag. Each independent check, if obtained, would confirm the agent type of one flagged call. We examine the path where the submitted labels agree with every check. The labels stand in for independent replies.

Retain each group's aggregate talk time and sale-call count. Keep the pooled number of refund-flagged calls, but withhold the split and any other records that could identify it. Every flag is eligible for either type, each affects one distinct sale call and no other constraint applies. All splits are feasible because the smaller sale-call count exceeds the number of flags. The identities of specific calls are unnecessary. A trusted subtotal giving the AI or staff share of refund-flagged calls settles the comparison with zero label checks. Targeted checks require a proposed type for every flag. With no submitted list, a checker cannot identify the targeted type in advance.

Let x of the 221 refund-flagged calls be AI-handled. The counts of sale calls without a refund are then 288 − x for AI and 746 + x for staff. Let A and H denote aggregate AI and staff talk time, respectively, and r the AI price per minute divided by the staff price. For illustrative linear prices, AI has higher talk expenditure per sale call without a refund when

~~~text
r × A / (288 − x) > H / (746 + x).
~~~

The left side increases with x while the right side decreases. At the reconstructed split x = 55, the break-even price ratio is 69.40%. In the illustrative 70% case, AI has higher talk expenditure precisely when x is at least 54. Confirming 54 flagged calls attributed to AI settles the comparison. With at most 53 total confirmations consistent with the submitted split, x = 53 and x = 55 both remain feasible. Full attribution of every refund flag requires 221 confirmations. An unverified flag can always switch sides under the eligibility assumptions. If checks contradict the submission, investigate the discrepancy.

For each price, the script compares all 222 splits using interval arithmetic. It also enumerates every feasible pair of confirmation counts for the submitted split. If we confirm a labels for AI and h for staff, every integer between a and 221 − h is still feasible. A plan settles the comparison exactly when both endpoints give the same verdict. This yields the minimum for identical unit cost. A simple rule targeting the needed type attains it.

| AI price relative to staff | Higher talk cost per qualifying call | Type to check | Exact minimum | Uniform order, mean checks |
|---|---|---|---:|---:|
| 50% | Staff | Staff | 113 | 150.22 |
| 60% | Staff | Staff | 141 | 187.44 |
| 70% | AI | AI | 54 | 214.07 |
| 80% | AI | AI | 29 | 114.96 |
| 90% | AI | AI | 5 | 19.82 |
| 100% | AI | None | 0 | 0.00 |

Both methods stop as soon as every feasible split gives the same decision. Under a uniform random permutation, the expected position of the jth label of a type with M occurrences is j × 222 / (M + 1). This follows by symmetry of the M + 1 gaps around those labels. The six prices illustrate sensitivity. They were chosen for this reanalysis. The JSON also checks nearby and more extreme ratios. At 69% the comparison favors AI, requiring 165 staff flags. The difference from 70% reflects proximity to break-even and unequal numbers of refund flags by type.

## What changes if the buyer allows sampling risk?

[waterdrop_screen.py](waterdrop_screen.py) uses the reconstructed aggregates in [waterdrop.json](waterdrop.json). Run `python -B waterdrop_screen.py` to reproduce [waterdrop_screen.csv](waterdrop_screen.csv). Suppose m labels of the needed type are proposed and k confirmations would prove the comparison. If the result is false, at most k − 1 of these m labels are correct. Drawing j of them uniformly without replacement and investigating any disagreement gives a false acceptance bound of C(k − 1, j) / C(m, j).

At 70%, the proposed 55 AI refund labels include at least two wrong labels if the proposed comparison is false. Sampling 50 of 55 gives a conditional bound of 0.006734. Sampling 49 gives 0.010101. This is a sensitivity exercise on the constructed list. It does not imply the company has missing or inaccurate refund records.
