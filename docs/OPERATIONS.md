# Operating START

## Health and monitoring

`GET /health/live` is process liveness. `GET /health/ready` checks the expected schema and configured Redis. Avoid exposing readiness details beyond the routing tier. `/v1/metrics` requires an `observe` credential and exports bounded route/method/status labels rather than tenant IDs or raw request text. HTTP latency includes the lifetime of an SSE response, so exclude `/v1/stream` from ordinary request-latency alerts.

Observe 5xx/429 rates, database pool saturation, Redis errors, producer spool depth and oldest pending item, pricing/usage/outcome coverage, and measured ingestion/report freshness. Configure alerts against the organization's traffic baseline; idle sources do not imply a failed ingestion pipeline.

## Credentials

Run `start-admin key-create` through the operator environment to issue a replacement. Update the producer secret, prove one successful ingestion, then run `start-admin key-revoke KEY_ID` for the previous credential. A rate-key identity changes with rotation; manage quotas at the organization's edge when a tenant-wide commercial limit is needed.

Keys are high-entropy opaque tokens stored only as peppered HMAC hashes in the database. They are not JWTs and contain no customer identity. Never put credentials into Git, report files, URL query strings, screenshots or support logs. The source/SDK exclude prompt and completion bodies by contract.

## Backups and retention

`python scripts/backup.py` writes an exclusive PostgreSQL custom-format dump and SHA-256/size manifest under `.private/backups/`, validates the archive listing and removes failed partial output. Use `python scripts/backup.py --verify PATH` to detect archive corruption. Encrypt and transfer it using the organization's backup platform. API-key hashes, tenant mappings and invoice metadata are still sensitive operational records. Back up the key pepper separately in the approved secret store. For managed PostgreSQL, enable point-in-time recovery and test restoration.

Restore into a new isolated database using the database owner's `pg_restore`, inspect its roles and reporter mappings, and rerun tests before switching traffic. Source reporting identities are external DB roles and must be provisioned/mapped deliberately in a restored environment. The repository does not auto-restore over a running database.

Set a retention policy before production based on the organization's requirements. The runtime has append-only privileges. An authorized maintenance identity must expire data in dependency order: linked outcomes and inference events, then journeys, with outbox retention coordinated with consumers' replay cursors. Keep invoice metadata and tariff versions according to the finance/audit policy. No automatic deletion or financial retention duration is invented by this project.

## Scaling

Keep PostgreSQL and Redis private. Add API replicas behind the HTTPS load balancer; do not give replicas operator credentials. Redis coordinates request limits and stream leases. Every tenant/mode's commit cursor is serialized deliberately. Test tenant skew and report query costs before selecting pool size, replicas or query intervals. For larger histories, add a new migration for partitioning/rollups after verifying them against exact request/outcome grains; do not average daily percentiles into an overall p95.

## SDK behavior

Use a private, backed-up local volume for the producer spool. Spools are bound to the exact endpoint and credential digest. Use a separate spool for each identity; drain the original before rotating credentials or upgrading an unbound v1.1 queue. Default bounds are 100,000 queued events, 100 events per batch and four attempts per flush. A full spool raises `BufferError`; the application must apply backpressure or route to an approved durable queue. A successful server acknowledgement is required before deletion. Multiple producer processes should use independent spools to preserve local event order.

The SDK does not follow redirects or inherit environment proxy settings. If an enterprise network requires a proxy, configure an approved `httpx` transport explicitly and maintain TLS verification. Do not enable insecure certificate bypasses.


The [v1.2 production guide](PRODUCTION_READINESS.md) defines the production override, release gates, backup restore rehearsal and bounded demo-only load tool. Retry-After supports bounded numeric and HTTP-date delays. A malformed acknowledgement preserves the queue; it never counts as successful delivery.
