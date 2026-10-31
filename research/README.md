# START — Stage-wise Token Analysis and Results Tracking

**Where is AI being used, how many tokens does it consume, who pays, and does the intervention improve platform outcomes?**

> **Included data: 100% SYNTHETIC.** This is a reproducible engineering and causal-method testbed, **not evidence about actual companies, customers, transactions, AI bills, or token expenditure**. Randomized-policy effects are programmed into the simulator, not externally established facts.

## What START does

START links multi-sided user journeys to request-level AI inference, stage-level funnel metrics, payer responsibilities, and operational outcomes. It separates **measured resource quantity**, **financial responsibility**, **economic benefit**, and **causal policy effects**.

| Research question | START measurement |
|---|---|
| Where are tokens consumed? | Discovery, Consideration, Booking, Fulfilment, Support, Retention |
| Who initiates and benefits? | Platform × stakeholder actor × economic beneficiary × stage |
| What resource is used? | Input/output tokens; cached input subset; reasoning subset; latency/errors |
| Who pays? | Enterprise metered, vendor bundle, partner-sponsored, fixed subscription |
| Does it help? | Policy ITT for booking, fulfilment, retention and contribution |
| Where is external AI? | Referral indicator, **unknown** upstream tokens and payer |

START evolved from a five-axis stakeholder-funnel concept. See [project architecture and stakeholder table](docs/ARCHITECTURE.md).

## What is inside

- **160,000** simulated eligible journeys across six **fictional** platform archetypes
- **116,788** simulated internal AI requests; **251,281,772** simulated input + output tokens
- **83,918** synthetic user clusters for policy-assignment analyses
- 10 compact, versioned analysis marts in CSV and a typed SQLite analytical store
- A dashboard that never hides synthetic status, methodology and payer distinctions
- Immutable compressed input snapshots and SHA-256 checksum validation
- 38 pipeline quality gates and independent release tests

### System overview

```mermaid
flowchart LR
    A[Synthetic journey + AI request inputs] --> B[Verify source hashes]
    B --> C[Validate and reconcile]
    C --> D[Stage/token + payer marts]
    C --> E[Randomized policy ITT]
    D --> F[SQLite + CSV outputs]
    E --> F
    F --> G[Streamlit exploration]
    F --> H[Excel research dashboard]
```

## Quick start

Python 3.11+ and Git are recommended. This package includes the synthetic inputs, so you do **not** need a paid AI API key, access to private company systems, or the previous START v0.5 release.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements-core.txt
python scripts/verify_inputs.py
python pipeline/build.py --root .
python -m unittest discover -s tests -v
python scripts/verify_outputs.py
```

### Explore in a web interface

```bash
python -m pip install -r requirements-app.txt
streamlit run app.py
```

Read-only explorer: stage usage and intensity, cross-sided roles, payer ledger, synthetic booking policy contrasts, and simulated fixed-fee sensitivity. Streamlit does not generate API requests or create external billing charges.

### Optional Excel workbook

A prebuilt [Excel dashboard](dashboard/START_v0_6_Causal_Token_Economics.xlsx) is included. `pipeline/build_dashboard.py` requires the additional `artifact_tool` package which may not be available in a standard public pip environment. The core pipeline and GitHub Actions CI do not require it.

![START v0.6 research dashboard preview](assets/dashboard_preview.png)

## Example results (synthetic only)

| Funnel stage | Simulated total tokens | Tokens per request |
|---|---:|---:|
| Consideration | 71,099,422 | 2,098 |
| Support | 64,483,607 | 3,278 |
| Fulfilment | 51,084,716 | 2,504 |
| Booking | 43,303,592 | 1,564 |
| Discovery | 12,798,660 | 1,283 |
| Retention | 8,511,775 | 1,650 |

High *total* token volume can arise from many interactions; high *per-request intensity* can arise from complex cases. **Neither directly establishes efficiency or ROI.**

Two tested treatment policies increase *simulated* booking conversion but lower *simulated* net contribution when fictional enterprise subscription fees are included. The treatment is **AI policy assignment**, not tokens spent, so these effects cannot be called causal marginal-token effects.

## Reproducible repository layout

```text
START-Tokenomics/
├── .github/workflows/quality.yml  # CI checks, rebuild and regression tests
├── .streamlit/config.toml        # clean visualization theme
├── app.py                        # interactive, read-only research explorer
├── inputs/                       # 4 compressed / compact synthetic inputs
├── pipeline/build.py             # ETL, attribution, ITT, output marts
├── pipeline/build_dashboard.py   # optional Excel export
├── gold/                          # 10 reference CSV marts and SQLite
├── dashboard/                     # Excel workbook
├── scripts/                       # integrity checks, publishing helpers
├── sql/                           # reproducible example queries
├── docs/                          # architecture, protocol, data dictionary
├── tests/                         # independent release checks
└── quality/                       # manifest and validation evidence
```

## Methodology and limitations

The assigned-policy contrast is estimated as an **intention-to-treat** effect across all eligible journeys. We use pre-assignment covariates and standard errors clustered by simulated user. We do not condition the denominator on using the chatbot. Token count is a post-assignment variable affected by task complexity; simple spend/conversion regressions would be confounded.

- Read [the causal protocol](docs/CAUSAL_PROTOCOL.md) before interpreting the estimates.
- Consult [the data dictionary](docs/DATA_DICTIONARY.md) for table grains and cost definitions.
- See [architecture](docs/ARCHITECTURE.md) for the five-axis framework and warehouse model.
- See [publishing and data policy](docs/PUBLISHING_AND_DATA_POLICY.md) before sharing.

### Important financial boundary

The fictional ledger has $219.83 in enterprise-metered inference costs and $4,320 in subscription fees. Vendor and partner inference burdens are accounted for separately. A fictional conversion factor of ₹84 per USD is applied only as part of the simulation. These are **not market prices, quotes, or actual bills**.

## Publish to GitHub

The prepared repository is a standalone project. The recommended GitHub repository name is **`START-Tokenomics`**. The default publishing scripts choose **private** visibility to avoid unintended disclosure. On Windows PowerShell:

```powershell
# Install GitHub CLI and sign in if needed
# https://cli.github.com/
gh auth login
./scripts/publish.ps1
```

On macOS/Linux: `bash scripts/publish.sh`. For manual GitHub setup or optional Streamlit deployment, see [GitHub setup](docs/GITHUB_SETUP.md). Review [publishing and data policy](docs/PUBLISHING_AND_DATA_POLICY.md) before switching to public.

**License:** not specified. Choose and add a software/data license intentionally before granting public reuse rights.

## New: controlled real-telemetry pilot (v0.7)

The separate **`pilot_app.py`** is an opt-in fictional-store task study with pre-request randomized assignment: scripted baseline vs a single AI call. With explicit `START_PILOT_LIVE=1`, a participant-controlled API key and a stable assignment secret, it captures **provider-reported** token quantities and response IDs alongside the **self-reported** outcome of whether the fictional task was resolved. The payer is *declared*; the modeled cost is a *tariff estimate*, not an audited invoice.

With the default `START_PILOT_LIVE=0`, it runs a **fixture-only** smoke test without calling any paid API. **No real provider measurements are included in this repository.**

```bash
python scripts/pilot_smoke.py
python -m unittest discover -s tests -p 'test_pilot.py' -v
streamlit run pilot_app.py
```

Read [the complete opt-in setup, evidence boundaries and security notes](docs/REAL_TELEMETRY_PILOT.md) before enabling live mode. Do **not** expose the unprotected pilot publicly as an enterprise application. The original `app.py`, synthetic reports and their statistical claims are unchanged. In this milestone we have created **live-measurement capability, not live-measurement evidence**.
