# Evidence for START

Which independent records could change a decision? The following tests use distinct sources. They do not link customers or transactions across providers. None supplies paired AI invoices and both partners' settlements. The USD 50 savings threshold remains a simulation.

| Source | What the public evidence allows | What the researchers varied |
|---|---|---|
| [Waterdrop insurance](insurance/WATERDROP.md) | Two aggregate execution logs for 42,537 eligible human and generative AI sales calls. The underlying individual records are private. | Reconstruct group counts from rounded estimates, withhold the split of refunded calls and vary assumed per-minute prices. |
| [Bank call center](bank/BANK.md) | Human service labels and queued return calls in 1999. Of 444,448 records, 346,718 meet the stated service and label criteria. | Split call types from staff labels and vary the precision of the common start time. No payment is inferred. |
| [BPI 2012 and 2017](lender/LENDER.md) | Two workflow logs from one Dutch lender with a change of system. | Compare phone-task starts and completions before an offer is accepted. A task does not prove connection or billing. |
| [BPI 2019](invoices/BPI_INVOICE.md) | A coatings manufacturer's log has invoice receipt and clearing events without a shared invoice key. | Use an illustrative 30-day target, compare two matching rules and bound the count over all feasible pairings. |
| [Fee verification](fee/README.md) | The original simulated bill and a historical tariff for a separate type of telecom query. | Prove a 77-check lower bound and a 78-draw upper bound for a one-sided 1% risk limit. Test how query prices affect the decision to audit. |

## Run the checks

Use Python 3.10 or later with assertions enabled and SQLite 3.25 or later. The scripts use the standard library. Keep the original archive next to this directory. From the directory containing the archive, run one of the following commands.

~~~sh
python -B enterprise/reproduce.py
python -B enterprise/reproduce.py --fetch
python -B enterprise/reproduce.py --data /path/to/sources
~~~

The first command checks the hashes, reconstructs the fee bounds from the original archive, and validates the insurance sampling calculation against the supplied aggregate file. The second adds all source-level tests using pinned public downloads. The third runs those same tests on local copies with no network access. Use --archive with a path if the original ZIP is elsewhere. Preserve original file bytes and line endings. The first two columns of SHA256SUMS give the digest and relative path for each supplied file.

For the local option, place these files inside the sources directory. Each linked study describes the original release and the exact public mirror used.

* insurance/logs/tableA1_summary_statistics.log and insurance/logs/tableA3_robust_notcontrols.log
* bank/january.txt through bank/december.txt using lower-case month names
* lender/BPI_Challenge_2012.xes.gz and lender/BPI_2017.xes.gz
* invoices/bpi2019.zip, the unmodified BPIChallenge2019_Original.zip under this shorter filename

The runner compares recomputed results with the supplied JSON and CSV outputs. It also checks bank results by matching and lender results using SQL. For an additional SQL check run `python -B enterprise/invoices/sql_verify.py /path/to/sources/invoices/bpi2019.zip`. No raw enterprise records are included in this directory. The bank data documentation requests acknowledgment and notification of Avi Mandelbaum. See [source credit](bank/BANK.md) before using the data.

The [original verification tests](../verification/README.md) cover Olist, Leeds, the simulated claims and the fee sensitivity grid. The [field study plan](../verification/field_validation.md) specifies the evidence needed to evaluate net savings in a deployment.
