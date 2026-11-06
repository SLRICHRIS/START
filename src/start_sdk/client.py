import hashlib
import json
import math
import os
import random
import sqlite3
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from threading import RLock
from urllib.parse import urlsplit

import httpx

from start_api.contracts import (
    GovernanceEvent,
    IngestAck,
    InvoiceEvent,
    JourneyEvent,
    OutcomeEvent,
    RateEvent,
    UsageEvent,
)

CONTRACTS = {
    "governance": GovernanceEvent,
    "telemetry": UsageEvent,
    "journeys": JourneyEvent,
    "outcomes": OutcomeEvent,
    "rates": RateEvent,
    "invoices": InvoiceEvent,
}


def retry_delay(value, attempt):
    fallback = min(8, 2**attempt)
    try:
        delay = float(value)
    except (TypeError, ValueError):
        try:
            delay = (parsedate_to_datetime(value).astimezone(UTC) - datetime.now(UTC)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            return fallback
    return min(30, max(0, delay)) if math.isfinite(delay) else fallback


class TelemetryClient:
    """Bounded durable outbox. Flush preserves event IDs and retries telemetry only."""

    def __init__(
        self,
        base_url: str,
        token: str,
        spool=".private/start_spool.sqlite",
        max_pending=100_000,
        transport=None,
    ):
        parsed = urlsplit(base_url)
        if not parsed.hostname:
            raise ValueError("A server hostname is required")
        if parsed.scheme != "https" and not (
            parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "testserver"}
        ):
            raise ValueError("Use HTTPS, or HTTP only for a local development server")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Credentials and query strings do not belong in the URL")
        if type(max_pending) is not int or max_pending < 1:
            raise ValueError("max_pending must be a positive integer")
        endpoint = base_url.rstrip("/")
        self._expected_mode = next(
            (mode for mode in ("live", "demo") if token.startswith("start_" + mode + "_")), None
        )
        self._http = httpx.Client(
            base_url=endpoint,
            headers={"Authorization": "Bearer " + token},
            timeout=10,
            follow_redirects=False,
            trust_env=False,
            transport=transport,
        )
        self._path = Path(spool)
        self._path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._lock = RLock()
        self.max_pending = max_pending
        self._db = sqlite3.connect(self._path, check_same_thread=False, timeout=10)
        os.chmod(self._path, 0o600)
        try:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS pending (kind TEXT NOT NULL, event_id TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(kind,event_id))"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS spool_binding (singleton INTEGER PRIMARY KEY CHECK(singleton=1), endpoint TEXT NOT NULL, credential_digest TEXT NOT NULL)"
            )
            self._db.execute("BEGIN IMMEDIATE")
            binding = (endpoint, hashlib.sha256(token.encode()).hexdigest())
            old = self._db.execute(
                "SELECT endpoint,credential_digest FROM spool_binding WHERE singleton=1"
            ).fetchone()
            if old is None:
                if self.pending:
                    raise ValueError(
                        "Legacy unbound spool has pending events; drain with the original SDK and credential before upgrading"
                    )
                self._db.execute("INSERT INTO spool_binding VALUES (1,?,?)", binding)
            elif old != binding:
                raise ValueError("Spool belongs to another endpoint or credential; use a separate spool")
            self._db.commit()
        except Exception:
            self._db.rollback()
            self._db.close()
            self._http.close()
            raise

    def enqueue(self, kind: str, event: dict):
        if kind not in CONTRACTS:
            raise ValueError("Unknown START event kind")
        validated = CONTRACTS[kind].model_validate(event)
        payload = validated.model_dump_json()
        event_id = str(validated.event_id)
        with self._lock:
            old = self._db.execute(
                "SELECT payload FROM pending WHERE kind=? AND event_id=?", (kind, event_id)
            ).fetchone()
            if old:
                if old[0] != payload:
                    raise ValueError("Conflicting event identifier in spool")
                return
            if self.pending >= self.max_pending:
                raise BufferError("START telemetry spool is full; caller must apply backpressure")
            self._db.execute("INSERT INTO pending VALUES (?,?,?)", (kind, event_id, payload))
            self._db.commit()

    @property
    def pending(self):
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM pending").fetchone()[0]

    def flush(self, max_batches=100, attempts=4):
        if type(max_batches) is not int or type(attempts) is not int or min(max_batches, attempts) < 1:
            raise ValueError("max_batches and attempts must be positive integers")
        delivered = 0
        # One flush at a time preserves journey -> usage -> outcome ordering.
        with self._lock:
            for _ in range(max_batches):
                rows = self._db.execute(
                    "SELECT rowid,kind,event_id,payload FROM pending ORDER BY rowid LIMIT 100"
                ).fetchall()
                if not rows:
                    break
                kind = rows[0][1]
                group = []
                for row in rows:
                    if row[1] != kind:
                        break
                    group.append(row)
                for attempt in range(attempts):
                    try:
                        response = self._http.post(
                            "/v1/" + kind, json={"events": [json.loads(r[3]) for r in group]}
                        )
                        if response.status_code in {429, 500, 502, 503, 504}:
                            if attempt == attempts - 1:
                                response.raise_for_status()
                            time.sleep(
                                retry_delay(response.headers.get("Retry-After"), attempt)
                                + random.uniform(0, 0.2)
                            )
                            continue
                        response.raise_for_status()
                        body = IngestAck.model_validate(response.json())
                        if body.accepted + body.duplicates != len(group):
                            raise ValueError("START ingestion acknowledgement did not reconcile")
                        if self._expected_mode and body.data_mode != self._expected_mode:
                            raise ValueError("START acknowledgement has a different data mode")
                        break
                    except httpx.TransportError:
                        if attempt == attempts - 1:
                            raise
                        time.sleep(min(8, 2**attempt) + random.uniform(0, 0.2))
                else:
                    raise RuntimeError("No delivery attempt completed")
                self._db.executemany(
                    "DELETE FROM pending WHERE kind=? AND event_id=? AND payload=?",
                    [(r[1], r[2], r[3]) for r in group],
                )
                self._db.commit()
                delivered += len(group)
        return delivered

    def close(self):
        self._http.close()
        self._db.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
