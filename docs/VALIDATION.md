# Production-hardening validation — 6 November 2026

START v1.2 passed [the full verification workflow](https://github.com/SLRICHRIS/START/actions/runs/42204709849) at commit `87882676097e6ee4cebc86972ff1e4efa4738d00`.

| Check | Observed result |
|---|---|
| API/SDK/admin/configuration suite | **151 passed, 3 skipped**; all three skips are PostgreSQL-only checks on the SQLite fixture variant |
| Administrative operations | Private bootstrap/key output, no secret logging, exclusive credential files, rotation/revocation and read-only scope-bound reporting login passed |
| Queue isolation | Endpoint/credential binding, ambiguous legacy queue refusal, malformed acknowledgement preservation and bounded retry delays passed |
| Request/outage boundaries | Upload byte/deadline limits, disconnect handling and redacted retryable database failures passed |
| PostgreSQL recovery | Exported snapshot restored into a new disposable database; table counts/content fingerprints matched; forced row policies and unscoped runtime isolation passed |
| Generated API/Power BI artifacts | Reproduced exactly; 72 PBIR documents and all field bindings passed |
| Microsoft model parser | 9 DirectQuery tables, 37 measures and 7 relationships passed |
| HTTP/SDK/SSE smoke | Real loopback HTTP, 100 synthetic journeys, 256 inference events, 4 governance observations, reconnect replay and a separate 200-write concurrent load passed |
| Production container with PostgreSQL | **200 synthetic writes, 8 workers, zero errors**; measured p50 **34.8 ms**, p95 **48.5 ms** on this CI host |
| Runtime dependencies | No known vulnerabilities returned by the locked-runtime advisory lookup in this run |
| Release and infrastructure configuration | Lint/format, credential scan, digest-pinned images, development/production Compose, Caddy validation, image build and production startup passed |

The load uses closed-loop, small metadata-only writes. It does not establish customer capacity, a production SLO or business impact. Its p95 threshold was deliberately unset because no deployment-specific target has been agreed. CI artifacts include `tests.xml`, `coverage.xml`, `recovery.json`, `http-smoke.json` and `postgres-load.json`.

The [first v1.2 recovery artifact](https://github.com/SLRICHRIS/START/actions/runs/42204164329/artifacts/13496131515) recorded matching content in 11 tables (237 synthetic rows), 7 forced-RLS tables, zero rows visible to the unscoped runtime login and a verified 67,295-byte archive. This is an isolated CI rehearsal, not off-host production recovery or a promised RTO.

Deployment-specific checks remain: native Power BI Desktop rendering/publishing; approved live provider, invoice and outcome reconciliation; actual DNS/TLS/private infrastructure; operator monitoring/retention; representative production load; encrypted off-host recovery; and owner-configured branch/environment protection. See [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md).

## Historical v1.1 validation

# Validation record — 6 November 2026

The v1.1 service-use governance extension passed [GitHub Actions verification](https://github.com/SLRICHRIS/START/actions/runs/42200711358) for code commit `1c923e501b028a8dc737c32df863cb03fc7420bf`.

| Check | Observed result |
|---|---|
| API/SDK/configuration/report suite | **114 passed**, 1 SQLite-side PostgreSQL-specific check skipped; isolated PostgreSQL and Redis services were available in CI |
| Governance contract and accounting | Unit separation, unknown versus zero charge, evidence references, scope isolation, idempotency and atomic rollback passed locally |
| Migration 0001 → 0002 → 0001 → 0002 | Passed on isolated SQLite; existing tenant data preserved and ORM metadata matched the upgraded schema |
| HTTP/SDK demo and SSE replay | Passed: 100 synthetic journeys, 256 inference events and 4 separate governance observations; no provider inference calls |
| Power BI schemas and field bindings | **72 PBIR JSON documents** passed; 9 DirectQuery tables, 37 measures, 7 declared relationships |
| Python lint, formatting and release file scan | Passed |
| PostgreSQL RLS / Redis | Passed in CI, including governance tenant/mode isolation and read-only reporting permissions |
| Microsoft TMDL parser | Passed in CI: 9 DirectQuery tables, 37 measures and 7 resolved relationships |
| Dependency advisory lookup | No known vulnerabilities returned for the locked runtime requirements in this CI run |
| Docker | Compose configuration, image build and production-mode API startup/readiness passed against isolated services |
| Power BI Desktop render/publish | Requires Windows Desktop; not executed locally |

The governance page measures only submitted observed uses. It neither detects all employee activity nor proves that budget exhaustion caused a switch. Its reported charges must not be added to inference estimates or invoice facts. The [governance guide](THIRD_PARTY_GOVERNANCE.md) defines these boundaries.

## Historical v1.0 validation — 31 October 2026


| Check | Observed result |
|---|---|
| New API/SDK/configuration/report tests | **42 passed**, 33 skipped because PostgreSQL integration services were unavailable locally or the check is PostgreSQL-specific |
| Preserved v0.7 research/pilot tests | **35 passed** |
| HTTP/SDK end-to-end smoke | **Passed**: 100 synthetic demo journeys, 256 telemetry requests, accounting aggregates reconciled, durable spool drained |
| SSE reconnect | **Passed** over loopback HTTP; replay continued after the supplied committed cursor |
| PBIR validation | **61 JSON documents** validated against cached, checksummed Microsoft schemas; all visual fields resolve to the model contract |
| Microsoft tabular model parser | **Passed**: 8 DirectQuery tables, 27 measures, 6 resolved relationships |
| Python lint and formatting | **Passed** with locked Ruff |
| Dependency advisory lookup | No known vulnerabilities returned for the locked runtime requirements at validation time; this is not a security certification |
| Compose source validation | Both Compose files passed the official Compose JSON schema |
| Release credential/file scan | Passed before packaging |
| PostgreSQL RLS/Redis integration | **Not run locally**; executable tests and isolated services are configured in GitHub Actions |
| Docker image build/runtime | **Not run locally** because a Docker daemon was unavailable; CI includes an image build |
| Native Power BI Desktop render/publish | **Not run in Linux**; required in the Windows deployment acceptance process |
| Actual customer/provider source | **Not connected**; requires the operator's authorized producer and reporting credentials |
| Representative production load and recovery | **Not claimed**; must be measured in the intended environment |

The HTTP smoke used generated demo records and a temporary SQLite database. It demonstrates the HTTP and durable-delivery path without substituting synthetic records for live evidence. The preserved research inputs remain separately identified as synthetic.

The TMDL check used Microsoft's `TmdlSerializer` through the supplied `tools/ValidateModel` project. It validates parsing, table/partition metadata and resolved relationships; it does not execute DAX against a Power BI engine or render visuals. The final Desktop pass must exercise the datasource, DAX results, visuals and actual capacity refresh policy.

