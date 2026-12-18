# Supporting measurements in the original archive

The full study archive includes the following analyses. All file paths are relative to its extracted START_Voice_Replication directory.

## Daily service denominators

The 2014 Let's Go! archive lacks 71 daily reports. One of the 294 available reports omits its success count. We retained 293 complete dates. January 1 ranked above January 2 on the eligible denominator (63/66 versus 47/50) and below it on all starts (63/77 versus 47/56). From January through June, 29.70% of untied pairs reversed. On all 43 dates from November 19 through December 31, the success and eligibility totals matched. The source gives no explanation. The paired comparisons share dates. See `fieldlog/README.md` and `fieldlog/summary.csv`.

## Planning versus obtaining evidence

| Simulated bill | Minimum confirmations | Median planning time | Memory |
|---|---:|---:|---:|
| 38,781 lines, cents, single balance per payer | 4,886 | 5.429 ms | 17.5 MiB |
| 38,781 lines, full precision, single balance per payer | 4,885 | 22.30 ms | 19.0 MiB |
| 38,781 lines, cents, balances for 4,848 blocks | 3,270 | 71.57 ms | 12.15 MiB |
| First 24 lines, cents, enumerate 5,639 assignments | 5 | 959.39 ms | 231.61 MiB |

The first two rows use disjoint exchanges. The last two rows enumerate within blocks. Each strategy assumes its own supplied balances. The tests used ten timed runs for the first two rows and five for the last two. Times are archived benchmarks and depend on hardware. They exclude preparation and all receipt collection. Sources are `extension/large.csv`, `extension/large_shuffle.csv` and `gain_scale/summary.csv`. The 4,847 extra trusted subtotals replace 1,616 receipts. They improve direct verification cost only if their combined incremental cost is less than the cost of 1,616 receipts.

## Simulated travel and agent minutes

Distances per stop are lognormal with median 2.4 km locally or 5.5 km remotely, log standard deviation 0.54 and limits 0.35–15 km. U incurred 1,024 fewer failed trips and 216 more successful collections than F. Across all attempts it saved 808 trips and 3,441 km. Applying the first trip distance to each return gave 3,722 km saved. Counting only final collections instead placed U 275 km above F. U reduced full travel in all 20 additional populations. Using only final collections reversed the comparison in 12.

Per verified report, U saved 50.37 m and added 0.641 agent minutes. The ratio is 78.6 m per extra agent minute (paired 95% interval 70.5–86.9). A linear emissions calculation would break even only if the emissions of one such minute equaled those of that distance. No emissions were measured. Sources are `resource_check/resource_balance.csv` and `robustness/cohorts.csv`.
