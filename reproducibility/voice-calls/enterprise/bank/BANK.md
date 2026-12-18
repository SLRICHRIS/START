# Callback service time in a bank call center

## Data and credit

I. Guedj and A. Mandelbaum, [“Anonymous Bank” Call-Center Data](https://serveng.technion.ac.il/files/Homeworks/callcenterdata/documentation.pdf), Technion, February 9, 2000. The documentation credits Ilan Guedj with organizing the data, allows free use, and asks users to acknowledge the source and notify Avi Mandelbaum. See page 1 of the documentation for the contact.

The [12 monthly files](https://github.com/Rajesh-Nair/Call-centre-timeseries-data-analysis/tree/1378c2d167b19c1bfff866e0b93663b5fe97c993/data) come from a public mirror at commit `1378c2d167b19c1bfff866e0b93663b5fe97c993`. The SHA-256 digest of each file is embedded in `bank_audit.py`. The raw files include identifiers. This supplement contains aggregate outputs only. Customer IDs play no role in any calculation.

The archive records calls at an Israeli bank in 1999. It covers a voice response unit and human service. TT is a specific service code. The customer asked the bank to call back, the returning agent became busy and the customer was queued. A TT record does not identify the original contact or all return calls. The bank's system predates modern generative voice agents. The data do not contain model charges, independent payment receipts or evidence that the bank lost links. This experiment asks how much information an auditor would need to verify the attribution of recorded work if two exports shared only selected keys.

## Reproduction

Run the following from this directory using Python 3.10 or later with assertions enabled. No third-party package is required. To avoid repeated downloads, place all twelve files named `january.txt` through `december.txt` in one directory. Retain the original bytes including their line endings.

~~~sh
python -B bank_audit.py --data /path/to/months > check_bank.json
python -B -c "import json; assert json.load(open('check_bank.json')) == json.load(open('bank_results.json'))"
python -B bank_crosscheck.py --data /path/to/months
~~~

Alternatively, replace `--data /path/to/months` with `--fetch` in each command that reads the data. Each script will download all 12 files into memory independently. No individual call data are printed.

## Cohort

From 444,448 lines we excluded 12 malformed rows and 5 with undocumented service codes. We trimmed whitespace in type and server fields. Of 444,431 remaining rows, 3,599 had outcome PHANTOM, 87,689 HANG and 353,143 AGENT. For AGENT we dropped 1,250 zero-second rows and 5,175 positive-duration rows without a recorded server. All 346,718 retained records have a positive duration equal to the difference between service start and end modulo one day. Each retained call is identified uniquely by date, numeric call ID and VRU line. We do not equate each recorded server label with a unique employee.

| AGENT records | TT | Other | Total |
|---|---:|---:|---:|
| Zero service seconds | 239 | 1,011 | 1,250 |
| Positive seconds, no server | 1,392 | 3,783 | 5,175 |
| Positive seconds, named server | 9,357 | 337,361 | 346,718 |

The source defines NO_SERVER as an indicator of no service. Among AGENT records with positive service time, that indicator occurs on 1,392 of 10,749 TT rows (12.95%) and on 3,783 of 341,144 others (1.11%). The 1,392 inconsistent TT records carry 39,662 recorded seconds. We cannot infer from the file whether service actually occurred on those calls. The retained TT rows account for 1,209,787 recorded seconds, or 336.05 hours. All inferences about the number of checks refer to the retained records. The results do not impute missing service or establish payroll hours.

## What is audited

The call export gives TT status and service duration in whole seconds for each line. The staffing export gives the count of each server label for every matching group. The shared key is the recorded date and duration, optionally refined by the service start hour, minute or second. We truncate time to the selected precision. A proposed link assigns each line to its original server. We allow every permutation of the recorded server labels within a group. We impose no additional scheduling or eligibility constraints. A check confirms one line's server using the recorded label as a stand-in for a separate source. All methods use the same group information, unit inspection cost and agreement path. Checking the full roster is a different question from checking only TT service time by server.

Consider a group of n records. Write a for the largest count of one server and b for the larger count of TT and non-TT records. The minimum number of checks for the TT service seconds by server is n − max(a,b). Leaving only one server or only one TT status unchecked suffices. In the first case the remaining assignments are forced by the roster. In the second, each server's unchecked TT count follows by subtraction. Conversely, if the unchecked records have multiple servers and both statuses, at least two records differ in both attributes. Otherwise all records of one status would have the same server as every record of the other status. Exchanging the two labels changes the two servers' TT totals by a positive duration and leaves all confirmations and roster counts intact. This proves necessity. Each group can change by itself, so group minima add even when the target is only the overall vector by server. Certifying every label needs n − a instead. The direct formula takes linear time using counts.

The separate cross-check treats TT and other rows as the two sides of a bipartite graph. An edge connects two rows of different server labels. Each disjoint edge requires at least one confirmation. A maximum matching independently attains the lower bound for each reported cohort. The script also enumerates 1,147,254 distinct claim-changing assignments in 5,042 ambiguous day groups with at most seven rows. It checks the exact minimum by subset enumeration and the greedy count by directly removing incompatible rivals.

## Matched comparisons

All heuristic methods update after each confirmation and stop as soon as no remaining cross-status pair differs in server. Ties use ascending numeric call ID, then VRU line.

* The most-rivals rule excludes the largest number of still possible assignments that change the group's TT totals by server. Let N be the multinomial number of distinct server assignments and M the product of multinomial counts preserving each status's server counts. If a server appears x times overall and y times within a status of size z, confirming one of that server's entries in that status leaves N x / n − M y / z wrong assignments. We choose the smallest such count. This ranks within-group rivals, without counting combinations of changes in other groups.
* The most-swaps rule chooses the line incident to the most remaining incompatible pairs. The minority-first rule chooses from the smaller remaining status. Callback-first chooses TT whenever there is a choice. The ID rule follows the tie order throughout.
* The most-swaps rule matched the minimum here. A small mathematical example shows why the empirical tie alone offers no general guarantee. For equal-duration records from three servers with TT counts (2,2,1) and other counts (2,2,0), the unique highest-degree line is the third server's TT call. Checking it still leaves four necessary confirmations. Checking all four non-TT records initially suffices.

| Shared time detail in addition to date and duration | Ambiguous TT groups | Exact | Most swaps | Minority first | TT first | ID order | Most rivals | Full labels |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| None | 6,395 | 7,484 | 7,484 | 7,499 | 7,758 | 7,915 | 8,054 | 178,810 |
| Hour | 1,558 | 1,579 | 1,579 | 1,584 | 1,639 | 1,645 | 1,580 | 31,554 |
| Minute | 30 | 30 | 30 | 30 | 30 | 30 | 30 | 667 |
| Second | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 |
| None, sessions of at least 5 seconds | 6,021 | 6,780 | 6,780 | 6,789 | 7,023 | 7,148 | 7,132 | 175,209 |
| None, sessions of at least 10 seconds | 5,475 | 5,909 | 5,909 | 5,917 | 6,052 | 6,157 | 6,119 | 172,226 |

The day-level key uses all 130,727 date-duration groups with no cap. The 6,395 groups where TT attribution is ambiguous contain 7,768 TT records and 615,692 TT seconds. In those groups alone full labels require 22,793 checks. The most-rivals rule needs extra checks in 228 groups. The two duration cutoffs are descriptive sensitivity analyses.

Restoring a trusted start minute in both exports replaces 7,454 confirmations relative to the date-duration key. If each confirmation costs c and fixed overhead is otherwise unchanged, the additional cost of restoring those minute fields must be less than 7,454c to reduce direct audit cost. Moving from minute to second saves 30 more checks. The calculation assumes synchronized source fields, which here come from the same archive. Independent systems may have clock drift, rounding and inconsistent IDs. A zero count does not resolve conflicting or missing source records. The dataset cannot identify an actual audit cost or the cause of any observed service time.
