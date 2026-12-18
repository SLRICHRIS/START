# Follow-up work in two releases from the same lender

## Data and provenance

B. van Dongen, [BPI Challenge 2012](https://doi.org/10.4121/uuid:3926db30-f712-4394-aebc-75976070e91f), Eindhoven University of Technology, 2012. B. van Dongen, [BPI Challenge 2017](https://doi.org/10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b), 4TU.Centre for Research Data, 2017. The [2012 catalogue](https://research.tue.nl/p/en/datasets/bpi-challenge-2012) identifies the loan log. The [2017 catalogue](https://research.tue.nl/p/en/datasets/bpi-challenge-2017) specifies that the Dutch financial institution and loan process were the same but the workflow system changed. The 2017 release covers online applications filed in 2016 with follow-up into February 2017. The years identify releases, not two independent institutions or randomized groups.

Both original XES headers identify real-life data, the corresponding DOI and a proprietary workflow system. The script reads the full compressed XES files from a [pinned public mirror](https://github.com/ERamaM/ProcessMiningDatasets/tree/b6f4acbca242b036c21384835922a4a931974937/XES). We checked the 2012 [second mirror](https://github.com/nazanin-ghaemizadeh/Process-Mining-with-Real-World-Financial-Loan-Applications/blob/87de48bdbe1a58cf361de83a10e9738eefef8743/BPI_Challenge_2012.xes.gz) and 2017 [second mirror](https://github.com/Patrick-Megard/ProcessMining-Loans/blob/be28c35d8d04ceba52cc564ccf84b379ece91279/Datasets/BPI%20Challenge%202017.xes.gz). The Git blob IDs match the primary mirror for each. This checks the snapshots against other copies. The original catalogue was used to verify provenance.

| File | Bytes | SHA-256 |
|---|---:|---|
| BPI_Challenge_2012.xes.gz | 3,342,406 | 5cd9cc16b9bcb20bd4aae45666a5d87479ddbf47e6371618b6ad217174cecdf3 |
| BPI_2017.xes.gz | 29,658,747 | 183c5e5189282779c811c78c33ff936351b3dd201165d612211fc220936f8249 |

## Run

Use Python 3.10+ with assertions enabled and SQLite 3.25 or later. Both modules are in the usual Python distribution. The script emits only aggregates. Use the online option or download the two pinned compressed files without altering their bytes and replace --fetch with --data /path/to/folder.

~~~sh
python -B lender.py --fetch > reproduced.json
python -c "import json; assert json.load(open('reproduced.json'))==json.load(open('lender_results.json'))"
~~~

## Operational definitions

The two task types are follow-up on offers and follow-up on incomplete files. The Dutch labels in 2012 are W_Nabellen offertes and W_Nabellen incomplete dossiers. The 2017 labels are W_Call after offers and W_Call incomplete files. Each application with an O_ACCEPTED completion, case-insensitive, enters the cohort once. In each release there was at most one such event per application. Only task events strictly earlier than that timestamp qualify. Group by application, as multiple offers can be recorded per application. No claim is made that a task refers to a particular offer. An accepted offer does not certify disbursement.

The primary question is whether an application had any recorded start of either phone task before offer acceptance. The comparison counts only COMPLETE records of these tasks, keeping the application cohort constant. We do not count schedules, pauses, aborts or completions as new task starts. For the separate repeated-work test, take the first and last START or RESUME of the same task type in the application. Count applications where this span exceeded 24 hours for at least one type. The span includes intervening idle time. The script cross-checks application counts, events, task groups and elapsed-time comparisons using SQLite with a separate outcome join.

| Quantity | 2012 release | 2017 release |
|---|---:|---:|
| Applications in full log | 13,087 | 31,509 |
| Lifecycle events in full log | 262,200 | 1,202,267 |
| Applications with accepted offer | 2,243 | 17,228 |
| Prior phone-task START in these applications | 2,243 | 17,228 |
| Prior phone-task COMPLETE in these applications | 2,243 | 1,989 |
| START or RESUME, same type over 24 hours apart | 1,865 | 14,826 |
| START alone, same type over 24 hours apart | 1,865 | 4,259 |

In 2017 a completion-only view would omit evidence of a recorded phone-task start in 15,239 of 17,228 applications (88.45%). The entire 2017 log includes many suspension and abort events and relatively few completions for these tasks. The two systems record lifecycle events differently. In particular RESUME is absent for these tasks in the 2012 log. The start-only comparison makes this sensitivity visible. No historical trend is inferred. A workflow transition is insufficient evidence of a telephone connection, duration, AI usage, payer or charge. The filtering is an analyst-created test. There is no evidence that the lender used this filter or billed incorrectly.
