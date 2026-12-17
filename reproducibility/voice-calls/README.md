# START voice-call replication package

**START: Verifying Who Pays for AI Voice Calls and Rework on Multi-Sided Service Platforms**

[Download the replication ZIP](./START_Voice_Agents_Replication.zip?raw=true) · [SHA-256 checksum](./SHA256SUMS)

The ZIP contains the Python simulation, 480,000 order-policy histories for 120,000 simulated orders, receipt lists, verification code, aggregate public data and instructions for obtaining the original external inputs. The home-collection orders, calls and payer assignments are simulated. The public records support separate checks of event logging and attribution.

## Run the checks

Use Linux or WSL with Python 3.12.16. Download the ZIP and checksum to the same directory. Run the following commands in that directory.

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

## Check the principal result

The split-bill comparison uses trusted balances, known callback types, accurate receipts and fees rounded to cents. The receipt counts below apply to these simulated bills.

| Claim | Minimum confirmations |
|---|---:|
| Field-partner callback spending decreased | 3,658 |
| The decrease reached USD 50 | 4,350 |
| Every payer assignment on both bills is correct | 8,965 |

The calculations are in `callback_audit/results/comparison.json`. The ordered receipts and disjoint swap groups are in the same directory. The operating-cost analysis uses unrounded fees and a different payment arrangement.

## Public sources

The default run uses the supplied extracts and summaries. For source-level checks see the README files in `fieldlog/`, `abm/`, `seller/`, `olist/` and `schema/` inside the ZIP. These specify the revisions, input checks and additional dependencies. The Olist derivatives retain [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The Let’s Go data notice is in `fieldlog/LICENSE-LetsGo.txt`.
