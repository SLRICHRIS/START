"""Bounded, demo-only HTTP load measurement. Never executes model inference."""

import argparse
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
from dotenv import dotenv_values

from start_api.contracts import IngestAck


def percentile(values, fraction):
    ordered = sorted(values)
    position = fraction * (len(ordered) - 1)
    lower = math.floor(position)
    return ordered[lower] + (ordered[math.ceil(position)] - ordered[lower]) * (position - lower)


def measure(base_url, token, requests=200, concurrency=8, max_p95_ms=None, transport=None):
    if type(requests) is not int or not 1 <= requests <= 10_000:
        raise ValueError("Use 1..10000 requests")
    if type(concurrency) is not int or not 1 <= concurrency <= 32:
        raise ValueError("Use 1..32 workers")
    if max_p95_ms is not None and (not math.isfinite(max_p95_ms) or max_p95_ms <= 0):
        raise ValueError("A supplied p95 threshold must be positive and finite")
    # Reuse the SDK's endpoint and credential boundary without creating a spool.
    from urllib.parse import urlsplit

    endpoint = urlsplit(base_url)
    if not endpoint.hostname or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment:
        raise ValueError("Use an endpoint without credentials or query strings")
    if endpoint.scheme != "https" and not (
        endpoint.scheme == "http" and endpoint.hostname in {"localhost", "127.0.0.1", "testserver"}
    ):
        raise ValueError("Use HTTPS or a loopback HTTP endpoint")
    with httpx.Client(
        base_url=base_url,
        headers={"Authorization": "Bearer " + token},
        timeout=15,
        trust_env=False,
        follow_redirects=False,
        transport=transport,
    ) as http:
        metadata = http.get("/v1/metadata")
        metadata.raise_for_status()
        if metadata.json().get("data_mode") != "demo":
            raise ValueError("Load measurement requires demo credentials; no write was attempted")

        def request_one(index):
            event = {
                "event_id": str(uuid4()),
                "occurred_at": datetime.now(UTC).isoformat(),
                "platform": "demo-load-check",
                "stakeholder": "operator",
                "stakeholder_step": "Assist",
                "stage": "Support",
                "provider": "demo",
                "model": "demo-load-model",
                "status": "success",
                "usage_evidence": "producer_reported",
                "input_tokens": 100,
                "output_tokens": 20,
                "cached_input_tokens": 0,
                "cache_write_tokens": 0,
                "latency_ms": 0,
            }
            start = time.perf_counter()
            response = http.post("/v1/telemetry", json={"events": [event]})
            response.raise_for_status()
            ack = IngestAck.model_validate(response.json())
            if ack.data_mode != "demo" or ack.accepted != 1 or ack.duplicates != 0:
                raise ValueError("Load acknowledgement did not reconcile")
            return (time.perf_counter() - start) * 1000

        started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            latencies = list(pool.map(request_one, range(requests)))
        duration = time.perf_counter() - started
    record = {
        "data_mode": "demo",
        "requests": requests,
        "concurrency": concurrency,
        "duration_seconds": duration,
        "requests_per_second": requests / duration,
        "p50_ms": percentile(latencies, 0.5),
        "p95_ms": percentile(latencies, 0.95),
        "max_p95_ms": max_p95_ms,
        "errors": 0,
        "interpretation": "Closed-loop synthetic metadata writes on this host; not a production capacity claim.",
    }
    if max_p95_ms is not None and record["p95_ms"] > max_p95_ms:
        raise RuntimeError("Measured p95 exceeded the supplied acceptance threshold")
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--credentials", required=True, type=Path)
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--max-p95-ms", type=float)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    env = dotenv_values(args.credentials)
    record = measure(
        env.get("START_API_URL", "http://localhost:8000"),
        env["START_API_KEY"],
        args.requests,
        args.concurrency,
        args.max_p95_ms,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
