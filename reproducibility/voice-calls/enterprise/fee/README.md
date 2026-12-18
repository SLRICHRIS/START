# How few single-line checks can a buyer use?

## Scope

Sections V and VI use simulated bills. The buyer wants to verify that the field partner's callback cost under targeted calling (F) exceeded that under universal calling (U) by at least USD 50. Balances, prices in cents, call types and links to the service records are trusted. The two bills have no shared constraints. A check returns one accurate payer label. An audit accepts when all replies confirm the submitted labels. The auditor may adapt the next query to earlier answers. The assignments are fixed before the random choices.

The risk limit is a 1% chance of accepting any fixed false assignment. The result concerns the largest possible number of line checks. It does not cover a cap on the average number, trusted aggregate checks or a rule that can reject a bill even when all replies confirm it.

## A checkable lower bound

The submitted difference is 53,587 − 45,512 = 8,075 cents. An error of at least 3,076 cents can put the decrease below 5,000. The published F swaps each move one callback to the platform and initial charges of equal total value to the partner. Their lines are disjoint. The witness in [bundles.csv](bundles.csv) groups the 4,886 swaps into 1,912 disjoint bundles worth at least 28 callback cents apiece. In each row, repeat the list of charges as many times as the first column indicates. For each charge take a fresh swap of that denomination. The script reconstructs the charges from the simulation, checks both sides of every swap and tests disjointness.

To construct the witness we enumerated nondecreasing lists of up to five available denominations whose sum reached 28 cents and would fall below 28 after removing the smallest. Integer packing with SciPy HiGHS maximized the number of bundles subject to the available swap counts. The proof needs only the supplied feasible packing. No assumption about optimizer performance or the best possible packing is needed.

Switch the payers on all lines in any 110 bundles. All balances survive and the decrease is at most 8,075 − 3,080 = 4,995 cents. Choose a uniform subset of 110 bundles. Fix the auditor's random choices. Following the replies that agree with the submission, 76 checks touch at most 76 bundles. The chance of missing the switched bundles is at least

    C(1912 − 76, 110) / C(1912, 110) = 0.01008467449.

Averaging over the auditor's random choices implies at least one fixed false assignment passes with probability above 1%. The conclusion holds for adaptive queries because every response on the missed path agrees with the submission.

## Upper bound and cost

For a false claim, at least 3,076 cents of F callback charges must be misassigned because the U balance already bounds the partner's U callback cost above. Draw from F callbacks independently with replacement, with probabilities proportional to their fees. Investigate any discrepancy. The miss probability for 78 draws is at most (1 − 3076/53587)^78 = 0.00994188512. The worst-case optimum is therefore either 77 or 78. Whether 77 always suffice remains open.

[Mosaic NetworX, Pennsylvania tariff No. 3](https://www.mosaicnetworx.com/wp-content/uploads/2021/07/PA-TRF-ACCESS-MOSAIC-2021-07-01-CUR03.pdf#page=67), section 5.4, printed page 62, gives a historical price of USD 0.10 per call record queried in a switched-access dispute. We use that price in a scenario with one paid query per check. It supplies no information about current AI providers' query fees, typical staffing costs or the contents of a payer receipt. For a USD 10 fee at a 10% invalid-claim rate, the most that verification can recover in expectation is USD 1. Querying 78 records at USD 0.10 costs USD 7.80 before setup, compared with USD 435 for 4,350 exact checks.

At the illustrative USD 0.50 fixed cost and a 1% conditional risk cap the conservative per-draw break-even price is USD 0.49 / 78, about USD 0.00628. The analogous exact threshold is USD 0.50 / 4,350. The [economic grid](../../verification/economics.csv) gives other scenarios.

Run `python -B certificate.py /path/to/START_Voice_Replication` or use the parent [runner](../reproduce.py). See [certificate.json](certificate.json) for the computed bounds.
