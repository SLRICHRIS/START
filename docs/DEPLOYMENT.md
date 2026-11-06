# Deployment and acceptance

Use the Compose stack for development and a controlled pilot. For a production organization, run the same API image against managed PostgreSQL and Redis where possible, use a managed secret store, and put the service behind the organization's HTTPS endpoint. `START_ENV=production` enforces PostgreSQL, Redis, explicit hostnames and disabled public docs, and verifies that the API connects as the non-owner `start_app` role.

The repository is an implementation and a repeatable verification suite. It does not certify a particular customer's capacity, security policy, recovery objective, throughput, Power BI license or data-source permissions.

## Identities

| Identity | Access |
|---|---|
| Migration/operator | Schema migrations, tenant/key provisioning, reporting login provisioning and maintenance |
| `start_app` database role | Auth-key lookup, scoped inserts/reads, outbox sequence; no table ownership or broad delete/update |
| Ingest credential | Register journeys, usage and final outcomes within one tenant/mode |
| Prices credential | Submit immutable tariff versions within one tenant/mode |
| Finance credential | Submit invoice-line metadata within one tenant/mode |
| Read credential | Tenant analytics and event stream |
| Observe credential | Aggregate service metrics |
| `start_bi_*` database login | Read-only facts/views, fixed tenant/mode mapping, no key-table access |

The runtime API container never receives the migration password. The ephemeral `admin` service receives the operator connection for the requested admin command. Reporting credentials are database credentials, distinct from API bearer credentials and AI-provider keys.

On Linux, run admin commands with `docker compose run --rm --user "$(id -u):$(id -g)" admin ...` so newly created private credential files belong to the host operator. The README's default commands target Docker Desktop on Windows. Keep the host `.private` directory restricted to that operator.

See [the v1.2 production and upgrade guide](PRODUCTION_READINESS.md) for the enforced Compose override, bound SDK spools, archive verification, restore rehearsal and measured load checks.

## Before external traffic

1. Create infrastructure in the appropriate region and private network; PostgreSQL 17 is the reference target. Migration execution needs permission to install `btree_gist` and provision roles. When a managed provider requires DBA assistance, perform those operations through its approved role administrator.
2. Run migrations once with the operator identity. Inspect the created roles: `start_app` must not own tables, be superuser or bypass RLS. The startup check rejects unsafe production use.
3. Set `START_ENV=production`, `START_ENABLE_DOCS=false`, and an explicit JSON `START_ALLOWED_HOSTS` list. For local health probes include `localhost`; add the deployed hostname. Supply app/Redis/pepper secrets through `*_FILE` or a secret manager. Use encrypted connections for remote PostgreSQL/Redis and verify the remote server's CA, for example psycopg `sslmode=verify-full` with `sslrootcert` and `rediss://`.
4. Configure HTTPS. For external traffic use `docker compose -f compose.yaml -f deploy/compose.tls.yaml -f deploy/compose.production.yaml up -d --build`. The final override forces production mode and disables documentation even if a development `.env` is present. Set `START_DOMAIN`, route the hostname correctly and keep API/DB/Redis ports private. Keep trusted proxy behavior bounded to the actual reverse proxy; the application does not authorize by forwarded client IP.
5. Create distinct live producer credentials with only their needed scopes. Bootstrap keys last 30 days and other keys default to 90 days. Record key IDs for rotation, then revoke broad bootstrap credentials. The pepper must be backed up securely; changing it invalidates all existing bearer credentials.
6. Instrument a real application's existing calls. Complete provider streams before emitting usage, keep retry attempts distinct and persist the event ID before sending. Preserve unknown usage on provider failures. A producer may report billing data only when authorized to do so.
7. Provision the Power BI reporter login, configure the private gateway and complete `POWER_BI.md` native checks. Configure capacity-compliant automatic page refresh per page.

## Required acceptance evidence

| Check | Required outcome |
|---|---|
| Unit/contract/security suite | Pass |
| PostgreSQL and Redis integration suite | Run against the deployed database version and pass; skipped tests are incomplete acceptance |
| API role separation | Owner credentials absent from the runtime; DB role lacks bypass/owner privileges |
| Tenant and live/demo isolation | API and Power BI identities cannot cross scopes |
| Delivery retries | Replaying an identical event has zero duplicate effect; conflicting IDs fail the batch |
| Source reconciliation | One approved live request matches provider usage and stage; one outcome matches its registered journey |
| Cost reconciliation | Match the approved tariff interval; unknown prices remain blank; invoice records remain separate |
| Native report | Open, refresh, inspect and save all pages in Windows Desktop; publish to the intended workspace |
| Freshness | Measure commit-to-API and commit-to-visible-report latency under the intended refresh policy |
| Load | Run representative concurrency/cardinality; record p50/p95/error rate and DB/Redis saturation; set limits accordingly |
| Recovery | Restore a current backup into an isolated database and rerun isolation/readiness checks |

No production throughput or recovery-time number is asserted before measuring it in the target environment. Multi-instance API workers share Redis limits and PostgreSQL state. Tenant-scoped transaction locks guarantee outbox cursor ordering; very high traffic for one tenant should be evaluated before changing this serialization strategy.

## Failure behavior

Redis failure rejects authenticated requests with 503 rather than silently disabling limits. Database failure fails readiness. Body limits apply to actual bytes, and per-key stream leases limit concurrent SSE readers to three. Streams reconnect after roughly 55 seconds; keep the last committed cursor and reconnect. Credentials are rechecked while a stream is open. The SDK keeps unacknowledged events on disk and retries transport/429/5xx failures without retrying model inference. Persistent 4xx failures need an operator correction and remain queued.

