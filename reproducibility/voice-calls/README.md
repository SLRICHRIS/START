# START voice-call replication package

**START: Verifying Who Pays for AI Voice Calls and Rework on Multi-Sided Service Platforms**

[Download the replication ZIP](./START_Voice_Agents_Replication.zip?raw=true) · [SHA-256 checksum](./SHA256SUMS)

The ZIP contains the Python simulation, 480,000 order-policy histories for 120,000 simulated orders, receipt lists, verification code, aggregate public data and instructions for obtaining the original external inputs. The home-collection orders, calls and payer assignments are simulated. The public records support separate checks of event logging and attribution.

## Enterprise records and sampling risk

The [enterprise studies](./enterprise/) cover an insurance voice agent, bank callbacks, two lending workflow logs and procurement clearings. They also check why a one-sided audit of the simulated USD 50 savings claim needs at least 77 line checks and at most 78 at 1% risk. The insurance inputs are public aggregate logs. Individual insurance records are private. The other public sources test attribution and record linkage. None establishes a commercial AI settlement.

Run `python -B enterprise/reproduce.py` from this directory for the offline checks. Add `--fetch` for the public-source analyses, or use `--data DIR` with [local copies](./enterprise/README.md). The scripts, aggregate results and input hashes are included.

## Verification experiments

The [verification folder](./verification/) contains the Olist and Leeds attribution tests, matched baselines for the USD 50 savings claim, the statistical sampling bounds, the audit cost scenarios and the field validation design. Keep that folder beside the original ZIP. From this directory run `python -B verification/verify.py` for the offline fee checks or `python -B verification/verify.py --fetch --populations` to include the public source records and 20 additional simulations. See the [verification instructions](./verification/README.md) for the offline source option.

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
