# Public spending check

## Source and attribution

Council spending, © Leeds City Council, 2022, [August release on Data Mill North](https://datamillnorth.org/dataset/council-spending-2gpp0). This information is licensed under the terms of the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

We used the [ODI Leeds cleaned snapshot](https://github.com/odileeds/council-spending-data/blob/791774c21f07d5388f88502fe9275abe3e3914a4/leeds/clean/2022-08.csv) at revision 791774c21f07d5388f88502fe9275abe3e3914a4. The release contains payment dates from several months. The snapshot preserves the fields used here. The SHA-256 checksum is d2b2bd6d2bd805c7dcf657b328cf1c304413035d1044ea510d20a70ff5a13b34.

## Run

Use Python 3.10 or later with assertions enabled. Both scripts use only the standard library. Run them in the same directory. With no path argument they download the pinned public CSV. To run offline, supply a copy of that file as the first argument to each script. Use the raw CSV without altering line endings. No source rows or beneficiary names are printed.

~~~sh
python leeds_audit.py > reproduced.json
python leeds_crosscheck.py
python -c "import json; assert json.load(open('reproduced.json')) == json.load(open('leeds_results.json'))"
~~~

## What is tested

Each distinct transaction number identifies a line. We exclude 1,998 redacted or missing beneficiary names out of 24,547 lines. We group the remaining lines by the exact beneficiary name and payment date. We exclude whole groups containing nonpositive amounts (238 groups), then groups with only one represented organisational unit (7,131 groups). Of the remaining 556 groups, 478 have at most 16 lines. The cap keeps subset enumeration tractable and excludes 78 larger groups. The retained 2,419 lines cover £11,060,857.66 of published spending. This is the amount in scope, not an estimate of economic benefit. Smaller caps give nested sensitivity checks.

Within each group every line can be assigned to any unit present. Amounts in integer pence, the observed purpose of each line, and each unit's total spending in the group are fixed. We derive the unit totals from the same records. The recorded unit on a transaction is the proposed label. In a confirmation the published label stands in for the answer an independent check would return. A true accounting audit would need independent balances and evidence. We do not interpret the groups as actual invoices, units as legally separate payers, or rivals as observed errors.

For full attribution we must rule out every alternative assignment. For the narrower claim we exclude only rivals that alter any cell in the group's matrix of spending by organisational unit and purpose. The two tasks each have their own rival sets. All methods for a given task start with the same set, accept only confirmed labels, and stop as soon as the last relevant alternative has been excluded. Checks have equal cost. The minimum is computed by exhaustive search in order of increasing subset size. Greedy selects the transaction that excludes the most remaining assignments. Largest selects the highest amount among lines on which at least one remaining rival differs. Both methods update after each confirmation and break ties by ascending transaction number. We add the counts across independent groups. Duplicate disagreement masks are counted with multiplicity for the greedy rule.

| Maximum lines | Groups | Lines | Ambiguous for labels | Exact / greedy / largest | Ambiguous for spending | Exact / greedy / largest |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 398 | 1,490 | 25 | 29 / 29 / 39 | 13 | 15 / 15 / 20 |
| 12 | 451 | 2,030 | 36 | 49 / 49 / 78 | 17 | 24 / 24 / 44 |
| 16 | 478 | 2,419 | 45 | 67 / 67 / 102 | 23 | 32 / 32 / 58 |

The spending claim takes 32 checks compared with 67 for full attribution. Of the 35 checks avoided, 28 arise because spending was already identified in 22 groups with ambiguous labels. Among the 23 groups where the spending claim was ambiguous, the comparison is 32 versus 39. Greedy tied the minimum at every tested cap.

The stress checks use the 16-line cohort. The 387 groups in which all amounts are distinct had no ambiguous assignments. Restricting to 414 groups with no repeated combination of amount, purpose and unit still leaves 25 groups with ambiguous labels and 10 with ambiguous spending. Identical records on those fields need not be duplicates, so the primary analysis retains every distinct transaction number. Restricting instead to the 385 groups with two units gives 19 groups with ambiguous labels and 16 with ambiguous spending.

The cross-check constructs all subsets matching each unit balance and combines disjoint subsets. It checks the resulting disagreement masks and multiplicities against the primary implementation for all 478 groups. A separate recursive search then verifies the minimum counts by branching over the disputed lines in a surviving rival. Both verification tasks depend on the stated assumptions and do not estimate actual collection costs or the prevalence of payment errors.
