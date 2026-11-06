# Production release: v1.2

This release hardens the existing API/SDK/report system. Production acceptance belongs to a particular deployment: it requires the organization's real source reconciliation, native Power BI validation, workload targets and recovery objectives. Repository CI supplies reproducible evidence for the software; it does not create a live customer deployment.

## Enforced software boundaries

| Boundary | Enforcement |
|---|---|
| Tenant and live/demo data | Scoped credentials plus forced PostgreSQL row policies; fixed reporting login scope |
| Producer spool identity | Durable binding to the exact endpoint and credential digest; raw credentials are never written to the spool |
| Delivery acknowledgement | Strict counts, cursor and mode validation before queue deletion; failures preserve the queue |
| Upload resources | Actual byte limit, a total upload deadline, edge header/upload limits and bounded production request concurrency |
| Dependency outages | Database connection/pool failures return redacted 503 responses with Retry-After; Redis limiting fails closed |
| Financial evidence | Unknown usage/cost remains unknown; estimates, invoices and governance observations remain distinct |
| Backups | Exclusive publication, PostgreSQL archive listing, SHA-256 and size manifest; incomplete archives are removed |
| Recovery | CI restores an exported, consistent snapshot into a new disposable database; compares row counts and content fingerprints; checks forced RLS and runtime isolation |
| Generated files | CI regenerates OpenAPI and Power BI artifacts and rejects drift |
| Supply chain | Runtime/base images are pinned to registry digests; Python dependencies are hash locked and GitHub Actions are commit pinned |
| Runtime | Non-owner database login, non-root API container, read-only filesystem, bounded resources and private service ports |

## Upgrade from v1.1

1. Back up the database and the pepper through the organization's protected backup platform.
2. Drain each existing producer spool using the previous SDK and its original endpoint/credential **before** upgrading. The new SDK refuses an unbound legacy spool that still contains pending records. It preserves that file for recovery rather than guessing its tenant.
3. Deploy the v1.2 image and update the SDK. There is no new database schema revision in v1.2: schema version 2 remains current. Run the normal migration command and verify readiness.
4. Use a separate spool for every credential and endpoint. When rotating credentials, drain the previous queue, configure a new spool with the replacement credential, prove ingestion and then revoke the old credential. If a compromised key was already revoked, preserve its queue for controlled recovery; do not bypass its binding or silently relabel its records.
5. Refresh and verify the six-page Power BI project against the intended reporting identity.

## Start a production configuration

Complete the existing private secret configuration and migrations first. Set the actual DNS hostname in `START_DOMAIN` and use all three Compose files:

```powershell
$env:START_DOMAIN = "start.your-company.example"
docker compose -f compose.yaml -f deploy/compose.tls.yaml -f deploy/compose.production.yaml config --quiet
docker compose -f compose.yaml -f deploy/compose.tls.yaml -f deploy/compose.production.yaml up -d --build
```

The production override forces production mode, disabled public API documentation and a hostname allowlist. It sets a concurrency ceiling of 100 and bounded Uvicorn backlog/keep-alive/shutdown settings. These are initial resource bounds, not a throughput guarantee. Caddy supplies HTTPS, upload/header deadlines and bounded headers; forwarded client headers are not used for authorization. Database/Redis/API ports remain bound to loopback in the reference stack.

Use managed private PostgreSQL/Redis, a secret store and verified TLS for a hosted organization where appropriate. The Compose reference is a single-host topology; it does not promise host-level high availability. Back up and protect the TLS volumes as required by the operator.

## Backup and recovery

```powershell
python scripts/backup.py
python scripts/backup.py --verify .private/backups/YOUR_BACKUP.dump
```

Each archive has a `.dump.json` manifest. Keep both together. Verification checks format, bytes and checksum; it is not encryption or a signature. Transfer backups to an encrypted, access-controlled off-host system and back up the pepper separately. Retention, point-in-time recovery, backup frequency, RPO and RTO must be selected for the deployment.

The automated restore rehearsal uses only synthetic test data on CI's isolated PostgreSQL service. It creates a uniquely named temporary database, restores with the matching PostgreSQL tools, checks the snapshot content and policies, and removes only that temporary database. Its measured duration is CI evidence, not the production RTO. Perform an equivalent restore on the actual backup destination and approved recovery host before accepting external traffic.

## Load acceptance

The load tool writes synthetic metadata and refuses live credentials before any write:

```powershell
python scripts/load_check.py --credentials .private/demo.env --requests 200 --concurrency 8 --output .private/load-result.json
```

It records closed-loop p50/p95, duration and requests/second and reconciles every acknowledgement. To enforce an agreed deployment SLO, add `--max-p95-ms YOUR_POSITIVE_THRESHOLD`. No default performance threshold is invented. The HTTP smoke runs this bounded workload automatically against an isolated local API; CI uploads the result and repeats the bounded write load against the production container with PostgreSQL. Test the actual PostgreSQL deployment with representative tenant skew, event sizes and Power BI refresh load before choosing capacity.

## Release procedure

1. Run lint/format, the API/SDK tests, the PostgreSQL/Redis suite, generated-artifact checks, Power BI JSON/TMDL validation and the credential scan.
2. Run the backup restore rehearsal, HTTP/SSE/load smoke, dependency audit, production Compose/Caddy validation and image build/startup checks.
3. Review the CI artifacts (`tests.xml`, `coverage.xml`, `recovery.json`, `http-smoke.json`, `postgres-load.json`) and the exact commit. Do not count a skipped integration test as acceptance.
4. Build and retain the reviewed image digest. Deploy the same immutable image through staging and production; configure registry access and image promotion in the organization's environment.
5. Apply migrations with the operator identity, start the runtime, verify health and tenant-scoped reconciliation, then admit external traffic. Prefer additive migrations and an application rollback to a schema-compatible prior image. Do not run destructive database downgrade commands as an automatic rollback.
6. The repository owner should protect `main`, require the verification workflow and independent review, restrict administrative bypasses and protect the production deployment environment. Those GitHub settings are separate from source-controlled CI and must be verified by the owner.

Outstanding deployment evidence remains explicit in [DEPLOYMENT.md](DEPLOYMENT.md): native Power BI Desktop render/publish, actual source/invoice reconciliation, organization-specific load, off-host recovery, monitoring/alerts, retention and rollout ownership. No live credentials or real patient records are needed for the repository checks.
