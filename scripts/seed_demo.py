"""Emit clearly synthetic events through the same authenticated API. Refuses live credentials."""

import argparse
import random
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
from dotenv import dotenv_values

from start_api.contracts import STEPS
from start_sdk import TelemetryClient


def seed(credentials, count=200, spool=".private/demo-spool.sqlite"):
    env = dotenv_values(credentials)
    base, token = env.get("START_API_URL", "http://localhost:8000"), env["START_API_KEY"]
    with httpx.Client(base_url=base, headers={"Authorization": "Bearer " + token}, trust_env=False) as http:
        result = http.get("/v1/metadata")
        result.raise_for_status()
        if result.json()["data_mode"] != "demo":
            raise SystemExit("Synthetic generation requires a demo credential; live data was not modified")
    rng, now = random.Random(42), datetime.now(UTC)
    from uuid import NAMESPACE_URL, uuid5

    with TelemetryClient(base, token, spool) as client:
        # A bounded daily illustration rate, stable identifiers make reseeding idempotent.
        midnight = datetime.combine(now.date(), datetime.min.time(), tzinfo=UTC)
        for offset in [-1, 0]:
            start = midnight + timedelta(days=offset)
            client.enqueue(
                "rates",
                {
                    "event_id": str(uuid5(NAMESPACE_URL, "start:demo-rate:" + start.date().isoformat())),
                    "occurred_at": start.isoformat(),
                    "valid_to": (start + timedelta(days=1)).isoformat(),
                    "provider": "demo",
                    "model": "demo-model-v1",
                    "input_per_million_usd": "2",
                    "cached_per_million_usd": "0.5",
                    "cache_write_per_million_usd": "3",
                    "output_per_million_usd": "8",
                    "source_reference": "FICTIONAL_DEMO_TARIFF_NOT_MARKET_PRICING",
                },
            )
        client.flush()
        for i in range(count):
            actor = rng.choice(list(STEPS))
            journey_id = str(uuid4())
            started = now - timedelta(seconds=rng.randint(60, 86_000) if count > 1 else 60)
            client.enqueue(
                "journeys",
                {
                    "event_id": str(uuid4()),
                    "journey_id": journey_id,
                    "occurred_at": started.isoformat(),
                    "platform": "demo-health-platform",
                    "stakeholder": actor,
                },
            )
            for j in range(rng.randint(1, 4)):
                inp, out = rng.randint(100, 4000), rng.randint(30, 800)
                unknown = rng.random() < 0.04
                client.enqueue(
                    "telemetry",
                    {
                        "event_id": str(uuid4()),
                        "journey_id": journey_id,
                        "occurred_at": (started + timedelta(seconds=j + 1)).isoformat(),
                        "platform": "demo-health-platform",
                        "stakeholder": actor,
                        "stakeholder_step": rng.choice(STEPS[actor]),
                        "stage": rng.choice(
                            ["Discovery", "Consideration", "Booking", "Fulfilment", "Support", "Retention"]
                        ),
                        "payer": rng.choice(
                            [
                                "enterprise_metered",
                                "enterprise_subscription",
                                "partner_funded",
                                "consumer_funded",
                            ]
                        ),
                        "beneficiary": actor,
                        "provider": "demo",
                        "model": "demo-model-v1" if rng.random() > 0.1 else "demo-unknown-rate",
                        "provider_request_id": "demo_" + uuid4().hex,
                        "status": "error" if unknown else "success",
                        "usage_evidence": "unreported" if unknown else "producer_reported",
                        "input_tokens": None if unknown else inp,
                        "output_tokens": None if unknown else out,
                        "cached_input_tokens": None if unknown else inp // 4,
                        "cache_write_tokens": None if unknown else 0,
                        "reasoning_output_tokens": None if unknown else out // 5,
                        "latency_ms": rng.randint(90, 2400),
                    },
                )
            if rng.random() < 0.85:
                booked = rng.random() < 0.65
                fulfilled = booked and rng.random() < 0.9
                retained = fulfilled and rng.random() < 0.4
                client.enqueue(
                    "outcomes",
                    {
                        "event_id": str(uuid4()),
                        "journey_id": journey_id,
                        "occurred_at": (started + timedelta(seconds=60)).isoformat(),
                        "booked": booked,
                        "fulfilled": fulfilled,
                        "retained": retained,
                        "resolved": rng.random() < 0.8,
                        "revenue_usd": str(rng.randint(20, 100) if booked else 0),
                        "non_ai_variable_cost_usd": str(rng.randint(10, 18) if booked else 0),
                    },
                )
            if i % 20 == 0:
                client.flush()
        # Four fictional service uses for the governance page; never inferred from journey traffic.
        for example in [
            {
                "service": "demo-trial-site",
                "approval_status": "unapproved",
                "data_classification": "confidential",
                "approved_budget_status": "exhausted",
            },
            {
                "service": "demo-reviewed-trial",
                "approval_status": "approved",
                "approval_reference": "DEMO_APPROVAL",
                "data_classification": "public",
                "approved_budget_status": "exhausted",
                "fallback_service": "demo-company-api",
                "fallback_approval_status": "approved",
                "fallback_reference": "DEMO_FALLBACK_APPROVAL",
                "funding_basis": "site_funded_trial",
                "funding_reference": "DEMO_TRIAL_TERMS",
                "allowance_unit": "site_credits",
                "allowance_remaining": "10000",
                "allowance_limit": "10000",
                "enterprise_charge_usd": "0",
                "charge_reference": "DEMO_ZERO_CHARGE_RECORD",
            },
            {"service": "demo-unknown-site"},
            {
                "service": "demo-near-limit",
                "approval_status": "approved",
                "approval_reference": "DEMO_APPROVAL",
                "data_classification": "public",
                "approved_budget_status": "near_limit",
                "allowance_unit": "tokens",
                "allowance_remaining": "500",
                "allowance_limit": "10000",
            },
        ]:
            client.enqueue(
                "governance",
                {
                    "event_id": str(uuid4()),
                    "occurred_at": now.isoformat(),
                    "team": "demo-product-ops",
                    "access_route": "third_party",
                    "reporting_source": "admin_reported",
                    **example,
                },
            )
        delivered = client.flush(max_batches=max(100, count * 4))
        print(
            f"DEMO ONLY: emitted {count} synthetic journeys through the API; final flush {delivered} events; pending {client.pending}"
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--credentials", type=Path, default=Path(".private/demo.env"))
    p.add_argument("--journeys", type=int, default=200)
    p.add_argument(
        "--continuous",
        action="store_true",
        help="Generate one demo journey every five seconds until interrupted",
    )
    args = p.parse_args()
    if not 1 <= args.journeys <= 10000:
        p.error("Use 1..10000 journeys per batch")
    if args.continuous:
        while True:
            seed(args.credentials, 1)
            time.sleep(5)
    else:
        seed(args.credentials, args.journeys)
