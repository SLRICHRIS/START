# START voice-call replication package

**START: Verifying Who Pays for AI Voice Calls and Rework on Multi-Sided Service Platforms**

## Reproduce the paper's audit results

[Download the audit package](./START_Audit_Replication.zip?raw=true) · [SHA-256 checksum](./START_Audit_Replication.sha256)

Start here for the receipt counts, the proof of the 78-check minimum, the audit prototype and the comparisons in Tables III–VI. The ZIP includes the simulated invoices, code, compact inputs, reference results, data sources and instructions. The original simulation archive below is needed only to regenerate the underlying histories and related outputs.

The platform claims that the field partner saved USD 80.75 on callbacks. The audit tests whether savings reached USD 50. On the two reference invoices, 4,350 matching receipts establish the claim with certainty. At a 1% limit on accepting a false claim, 78 fee-weighted draws suffice and no strategy using at most 77 checks meets the limit under the paper's assumptions. These results apply to simulated invoices. Olist orders and Leeds payments test attribution using published transactions.

Download the audit ZIP and its checksum to the same directory. Run these offline checks with Python 3.10 or later.

```sh
sha256sum -c START_Audit_Replication.sha256
unzip START_Audit_Replication.zip
cd START_Audit_Replication
python -B checks/verify.py
python -B comparisons/certificate.py
python -B comparisons/certificate_mix.py checks/fees.csv
python -B comparisons/verify_report.py comparisons
python -B prototype/test_audit.py
```

The first script checks the original bound. The next two independently rule out 77 checks. Open `START_Audit_Demo.html` locally to explore the threshold. See `README.txt` for the 21 invoice pairs, the two public datasets, audit costs, trial planning and the optional bootstrap analysis. The public-data scripts check the original CSVs against their pinned hashes.

## Original simulation and order histories

[Download the simulation ZIP](./START_Voice_Agents_Replication.zip?raw=true) · [SHA-256 checksum](./SHA256SUMS)

The ZIP contains the Python simulation, 480,000 order-policy histories for 120,000 simulated orders, receipt lists, verification code, aggregate public data and instructions for obtaining the original external inputs. The home-collection orders, calls and payer assignments are simulated. The public records support separate checks of event logging and attribution.

## Enterprise records and sampling risk

The [enterprise studies](./enterprise/) cover an insurance voice agent, bank callbacks, two lending workflow logs and procurement clearings. The original calculation gives a range of 77 to 78 checks for the simulated USD 50 claim at 1% risk. The audit package above closes this gap. The insurance inputs are public aggregate logs. Individual insurance records are private. The other public sources test attribution and record linkage. None establishes a commercial AI settlement.

Run `python -B enterprise/reproduce.py` from this directory for the offline checks. Add `--fetch` for the public-source analyses, or use `--data DIR` with [local copies](./enterprise/README.md). The scripts, aggregate results and input hashes are included.

## Verification experiments

The [verification folder](./verification/) contains the Olist and Leeds attribution tests, matched baselines for the USD 50 savings claim, the statistical sampling bounds, the audit cost scenarios and the field validation design. Keep that folder beside the original ZIP. From this directory run `python -B verification/verify.py` for the offline fee checks or `python -B verification/verify.py --fetch --populations` to include the public source records and 20 additional simulations. See the [verification instructions](./verification/README.md) for the offline source option.

## Regenerate the original simulation

Use Linux or WSL with Python 3.12.16. Download the simulation ZIP and `SHA256SUMS` to the same directory. Run the following commands in that directory.

```sh
sha256sum -c SHA256SUMS
unzip START_Voice_Agents_Replication.zip
cd START_Voice_Replication
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B run.py --hashes
```

For a fresh simulation including all seven sensitivity scenarios and 20 additional populations, run `python -B run.py --rebuild --populations --workers 4` from the extracted study directory. The scripts regenerate local outputs. Use a clean extraction when rechecking distribution hashes and keep Python assertions enabled.

## Check the exact receipt counts

The split-bill comparison uses trusted balances, known callback types, accurate receipts and fees rounded to cents. The receipt counts below apply to these simulated bills.

| Claim | Minimum confirmations |
|---|---:|
| Field-partner callback spending decreased | 3,658 |
| The decrease reached USD 50 | 4,350 |
| Every payer assignment on both bills is correct | 8,965 |

The calculations are in `callback_audit/results/comparison.json`. The ordered receipts and disjoint swap groups are in the same directory. The operating-cost analysis uses unrounded fees and a different payment arrangement.

## Public sources

The default run uses the supplied extracts and summaries. For source-level checks see the README files in `fieldlog/`, `abm/`, `seller/`, `olist/` and `schema/` inside the ZIP. These specify the revisions, input checks and additional dependencies. The Olist derivatives retain [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The Let’s Go data notice is in `fieldlog/LICENSE-LetsGo.txt`.
