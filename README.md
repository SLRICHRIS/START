# START

[Repository](https://github.com/SLRICHRIS/START) · [Continuous integration](https://github.com/SLRICHRIS/START/actions/workflows/ci.yml)
### Stage-wise Token Analysis and Results Tracking

**Connect each AI request to its workflow stage, stakeholder, payer and reported business outcome.**

START v1.2 includes an authenticated telemetry API, PostgreSQL reporting views, a durable Python SDK, and a native Power BI project to the earlier research testbed. Applications send metadata from their existing AI calls; the service does not need their model-provider API keys.

| Capability | Implementation |
|---|---|
| Event ingestion | FastAPI; strict versioned contracts; atomic batches of up to 100 events |
| Durable delivery | Endpoint/credential-bound SQLite outbox; strict acknowledgements; bounded retry and backpressure |
| Access control | Expiring, revocable, scoped credentials bound to one tenant and one data mode |
| Storage | PostgreSQL 17; database row policies; immutable event facts; versioned migrations |
| Live updates | Committed event stream with reconnect cursors; DirectQuery reporting |
| Service-use governance | Third-party approval, funding evidence, allowance units, exhausted budgets and approved fallbacks |
| Financial accounting | Decimal tariff estimates, explicit pricing coverage, separate invoice facts |
| Power BI | Six PBIR pages, nine DirectQuery tables, 37 DAX measures; no embedded credentials |
| Operations | Redis rate limits, request limits, readiness probes, protected Prometheus metrics |
| Delivery | Production Compose override, hash-locked dependencies, generated-artifact checks and Windows instructions |
| Recovery | Verified backup archives, checksum manifests and an isolated PostgreSQL restore rehearsal |

**Release status:** production-hardened software with a [v1.2 release and upgrade guide](docs/PRODUCTION_READINESS.md), executable checks and an explicit [deployment acceptance guide](docs/DEPLOYMENT.md). Live source access, host deployment, capacity settings and the final Power BI Desktop render require the operator's environment. This repository does not claim a deployed enterprise service or independently verified financial returns.

## Data path

```mermaid
flowchart TD
  A[Application telemetry SDK] --> C[Authenticated START API]
  B[Journey, outcome and invoice producers] --> C
  D[Redis limits] --> C
  C --> E[PostgreSQL facts and reporting views]
  E --> F[Power BI DirectQuery report]
  C --> G[Committed event stream]
```

Data becomes queryable after the ingestion transaction commits. Power BI displays it when its next query runs. Use automatic page refresh for an open report; the Power BI service capacity controls the allowed interval. There is no claim of universal subsecond visual refresh.

## Start on Windows

Install Python 3.12+, Git and Docker Desktop with Compose. Power BI Desktop is needed to open and publish the report.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --require-hashes -r requirements.lock
python -m pip install --no-deps -e .
python scripts/configure.py
docker compose up -d db redis
docker compose run --rm admin start-admin migrate
docker compose up -d --build api
docker compose run --rm admin start-admin init --name "START Demo" --mode demo --out .private/demo.env
python scripts/seed_demo.py --credentials .private/demo.env --journeys 200
```

Open `http://localhost:8000/docs` in development to inspect the API. It requires a bearer credential for application operations. The credentials file stays in `.private/`; it is excluded from Git. The seed command refuses live credentials.

For PostgreSQL connection details, read `.private/demo.env` locally and use its tenant UUID:

```powershell
docker compose run --rm admin start-admin reporter-create --tenant YOUR_TENANT_UUID --mode demo --role start_bi_demo --out .private/powerbi-demo.env
```

Open [`powerbi/START.pbip`](powerbi/START.pbip), enter the PostgreSQL reporting username/password from that private file, and use the [Power BI guide](docs/POWER_BI.md) for refresh and publishing. Server defaults to `localhost:5432`, database to `start`.

## Connect real telemetry

Create a **live** tenant with `start-admin init --name "Your organization" --mode live --out .private/live-admin.env`. Use the returned tenant UUID to create separate `ingest`, `read`, `prices`, `finance` and `observe` credentials. Rotate the bootstrap credential after creating these roles.

```powershell
docker compose run --rm admin start-admin key-create --tenant YOUR_TENANT_UUID --mode live --producer booking-service --scopes ingest --out .private/booking-service.env
```

Instrument the application's existing OpenAI Responses / Chat Completions or Anthropic Messages result using [`examples/instrument_existing_call.py`](examples/instrument_existing_call.py). Register eligible journeys before assistance, send completed provider usage once per call attempt, and attach one final business outcome per journey. Other providers can submit the same normalized contract. START does not poll consumer chat accounts, infer inaccessible token quantities, or execute paid inference as part of setup.

Supply your actual, bounded tariff intervals through `/v1/rates`. Unsupported prices remain unknown. Import actual invoice line metadata separately through `/v1/invoices`; never add invoice amounts to tariff estimates as though both were independent costs.

## Power BI pages

| Page | Decisions supported |
|---|---|
| Executive overview | Where requests, tokens and known costs concentrate |
| Stakeholder and stage economics | Which actor, step, canonical stage and payer drive usage |
| Reliability and token accounting | Coverage, provider/model errors, latency and cache usage |
| Contribution and payer ledger | Reported contribution, complete cohort estimates and invoice records |
| Evidence, coverage and freshness | Unknown prices, missing usage/outcomes, live/demo scope and latest ingestion |
| Third-party usage and credit governance | Observed external use, funding claims, approval evidence, allowance snapshots and fallback gaps |

The Date dimension filters usage by usage date and journeys/outcomes by **journey registration cohort**. Stage filters usage; it does not invent a stage-level conversion denominator. Cohort contribution uses only linked enterprise-metered usage and explicitly excludes fixed fees. See the [metric definitions](docs/METRICS.md).

## Third-party AI and credit exhaustion

Record observed uses through `POST /v1/governance` or `client.enqueue("governance", event)`. The sixth Power BI page separates site credits from model tokens, reported free usage from unknown cost, and service approval from the model brand. It shows observed external uses after company budget exhaustion and gaps in approved fallbacks. Unknown activity is not inferred; post-exhaustion use is not a causal finding. Governance charges stay separate from inference estimates and invoices.

See the [field definitions, example and interpretation limits](docs/THIRD_PARTY_GOVERNANCE.md). The existing demo seed includes four fictional examples. For an existing v1.0 database, run `start-admin migrate` before starting v1.1; readiness now requires schema version 2. Review the sixth page in Power BI Desktop after updating the project.

## Verify

```powershell
python -m pip install --require-hashes -r requirements-dev.lock
python -m pytest -q
python scripts/check_generated.py
python scripts/validate_powerbi.py
python scripts/release_check.py
```

PostgreSQL/Redis integration tests run when their isolated test URLs are configured, as in [CI](.github/workflows/ci.yml). Tests that need these services are visibly skipped when they are absent. Microsoft schema checks and field-binding checks do not replace a native Desktop render. The optional TOM validator parses the TMDL with Microsoft's tabular library.

For an isolated HTTP/SDK demonstration without Docker, run `python scripts/smoke_local.py`. It creates and removes a temporary SQLite demo database and verifies stream replay. This is not a substitute for the PostgreSQL acceptance tests.

See [validation evidence](docs/VALIDATION.md) for this package's completed and outstanding checks. To publish the source, follow the [GitHub guide](docs/GITHUB.md); the existing START repository receives updates through reviewed commits. The publishing scripts can create a separate private repository when needed.

## Production operation

Use the [production guide](docs/PRODUCTION_READINESS.md) for the hardened Compose override, SDK spool upgrade/credential rotation, verified backups, restore evidence and demo-only load acceptance. HTTP uploads have a bounded total read deadline; transient database failures return retryable, redacted responses. CI checks recovery, generated artifacts and the production container in addition to tenant isolation and accounting.

## Repository map

| Path | Contents |
|---|---|
| `src/start_api/` | API, contracts, accounting, access control and admin CLI |
| `src/start_sdk/` | Durable telemetry client and provider result adapters |
| `migrations/` | Frozen schema revision, PostgreSQL security and reporting views |
| `powerbi/` | Native PBIP, TMDL semantic model, PBIR report and schema cache |
| `deploy/` | Database role initialization and TLS configuration |
| `docs/` | API contract, operations, accounting and connection instructions |
| `research/` | Preserved v0.7 synthetic research warehouse and local pilot |
| [Voice-call replication package](reproducibility/voice-calls/) | Simulation data, Python code, receipt lists and reproduction instructions |

The research archive retains its original provenance and limitations. Its synthetic rows are not imported into live production facts. Product ownership: **S. L. Richris**. No software/data reuse license has been added to the earlier research material.

