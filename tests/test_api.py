from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from start_api.models import APIKey


def post(env, endpoint, event, who="a"):
    return env["client"].post("/v1/" + endpoint, json={"events": [event]}, headers=env["headers"](who))


def summary(env, who="a"):
    return env["client"].get("/v1/analytics/summary", headers=env["headers"](who)).json()


def test_health_and_authentication(env):
    c = env["client"]
    assert c.get("/health/ready").status_code == 200
    assert c.get("/v1/metadata").status_code == 401
    assert c.get("/v1/metadata", headers={"Authorization": "Bearer invalid"}).status_code == 401
    assert c.get("/v1/metadata", headers=env["headers"]()).json()["data_mode"] == "live"


def test_scope_is_enforced(env, usage):
    assert post(env, "telemetry", usage, "reader").status_code == 403


def test_idempotency_and_conflict_rollback(env, usage):
    a = post(env, "telemetry", usage)
    assert a.status_code == 201, a.text
    assert a.json()["accepted"] == 1
    retry = post(env, "telemetry", usage)
    assert retry.json()["duplicates"] == 1
    fresh = {**usage, "event_id": str(uuid4()), "provider_request_id": "new_" + uuid4().hex}
    conflict = {**usage, "latency_ms": 200}
    r = env["client"].post("/v1/telemetry", json={"events": [fresh, conflict]}, headers=env["headers"]())
    assert r.status_code == 409
    assert summary(env)["requests"] == 1


def test_provider_reference_deduplication(env, usage):
    assert post(env, "telemetry", usage).status_code == 201
    assert post(env, "telemetry", {**usage, "event_id": str(uuid4())}).status_code == 409
    assert summary(env)["requests"] == 1


def test_tenant_and_demo_live_isolation(env, usage):
    assert post(env, "telemetry", usage).status_code == 201
    assert summary(env, "a")["requests"] == 1
    assert summary(env, "b")["requests"] == 0
    assert summary(env, "demo")["requests"] == 0
    assert post(env, "telemetry", usage, "demo").status_code == 201
    assert summary(env, "a")["requests"] == 1
    assert summary(env, "demo")["requests"] == 1


def test_decimal_pricing_and_no_double_counting(env, usage, rate):
    assert post(env, "rates", rate).status_code == 201
    assert post(env, "telemetry", usage).status_code == 201
    r = summary(env)
    # (500*2 + 400*.5 + 100*4 + 200*8)/1e6 = .0032; reasoning is already in output.
    assert Decimal(r["known_estimated_cost_usd"]) == Decimal("0.0032")
    assert r["known_tokens"] == 1200
    assert r["pricing_coverage"] == 1
    row = env["client"].get("/v1/analytics/stages", headers=env["headers"]()).json()["rows"][0]
    assert Decimal(row["known_estimated_cost_usd"]) == Decimal(".0032")


def test_unknown_usage_and_prices_are_not_zero(env, usage):
    for name in [
        "input_tokens",
        "output_tokens",
        "cached_input_tokens",
        "cache_write_tokens",
        "reasoning_output_tokens",
    ]:
        usage[name] = None
    usage["usage_evidence"] = "unreported"
    usage["status"] = "error"
    assert post(env, "telemetry", usage).status_code == 201
    r = summary(env)
    assert r["known_tokens"] is None
    assert r["complete_estimated_cost_usd"] is None
    assert r["usage_coverage"] == 0
    assert r["unpriced_requests"] == 1


def test_unknown_cache_write_tariff_is_unpriced(env, usage, rate):
    rate["cache_write_per_million_usd"] = None
    assert post(env, "rates", rate).status_code == 201
    assert post(env, "telemetry", usage).status_code == 201
    assert summary(env)["unpriced_requests"] == 1


def test_no_cross_tenant_rate_lookup(env, usage, rate):
    assert post(env, "rates", rate, "b").status_code == 201
    assert post(env, "telemetry", usage).status_code == 201
    assert summary(env)["unpriced_requests"] == 1


def test_overlapping_and_immutable_rates(env, rate):
    assert post(env, "rates", rate).status_code == 201
    assert post(env, "rates", rate).json()["duplicates"] == 1
    assert post(env, "rates", {**rate, "event_id": str(uuid4())}).status_code == 409


def test_rate_validity_allows_history_and_scheduled_future(env, rate):
    now = datetime.now(UTC)
    for start, end in [
        (now - timedelta(days=365), now - timedelta(days=300)),
        (now + timedelta(days=2), now + timedelta(days=3)),
    ]:
        entry = {
            **rate,
            "event_id": str(uuid4()),
            "occurred_at": start.isoformat(),
            "valid_to": end.isoformat(),
        }
        assert post(env, "rates", entry).status_code == 201
    assert post(env, "rates", {**rate, "valid_to": None}).status_code == 422


@pytest.mark.parametrize(
    "change",
    [
        {"input_tokens": True},
        {"output_tokens": -1},
        {"cached_input_tokens": 1100},
        {"reasoning_output_tokens": 300},
        {"stakeholder_step": "Read private research"},
        {"occurred_at": "2026-01-01T10:00:00"},
        {"tenant_id": "foreign"},
        {"data_mode": "demo"},
        {"prompt": "PRIVATE_SHOULD_NOT_BE_REFLECTED"},
        {"input_tokens": "1000"},
        {"input_tokens": None},
        {"latency_ms": -1},
    ],
)
def test_rejects_invalid_or_sensitive_payloads(env, usage, change):
    r = post(env, "telemetry", {**usage, **change})
    assert r.status_code == 422
    assert "PRIVATE_SHOULD_NOT_BE_REFLECTED" not in r.text
    assert summary(env)["requests"] == 0


def test_future_event_rejected(env, usage):
    usage["occurred_at"] = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
    assert post(env, "telemetry", usage).status_code == 422


def test_revocation_and_expiration(env):
    with Session(env["owner"]) as s:
        key = s.get(APIKey, env["key_ids"]["a"])
        key.revoked_at = datetime.now(UTC)
        s.commit()
    assert env["client"].get("/v1/metadata", headers=env["headers"]()).status_code == 401
    with Session(env["owner"]) as s:
        key = s.get(APIKey, env["key_ids"]["reader"])
        key.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        s.commit()
    assert env["client"].get("/v1/metadata", headers=env["headers"]("reader")).status_code == 401


def test_journey_cohort_denominator_is_not_chatbot_users(env, usage):
    start = datetime.now(UTC) - timedelta(seconds=20)
    journeys = [
        {
            "event_id": str(uuid4()),
            "journey_id": str(uuid4()),
            "occurred_at": start.isoformat(),
            "platform": "test-platform",
            "stakeholder": "patient",
        }
        for _ in range(2)
    ]
    for j in journeys:
        assert post(env, "journeys", j).status_code == 201
    usage["journey_id"] = journeys[0]["journey_id"]
    assert post(env, "telemetry", usage).status_code == 201
    outcome = {
        "event_id": str(uuid4()),
        "journey_id": journeys[0]["journey_id"],
        "occurred_at": datetime.now(UTC).isoformat(),
        "booked": True,
        "fulfilled": True,
        "retained": False,
        "revenue_usd": "100",
        "non_ai_variable_cost_usd": "60",
    }
    assert post(env, "outcomes", outcome).status_code == 201
    r = summary(env)
    assert r["eligible_journeys"] == 2
    assert r["booking_rate_all_eligible"] == 0.5
    assert r["outcome_coverage"] == 0.5
    assert post(env, "outcomes", {**outcome, "event_id": str(uuid4())}).status_code == 409


def test_journey_must_exist_in_same_scope(env, usage):
    usage["journey_id"] = str(uuid4())
    assert post(env, "telemetry", usage).status_code == 409


def test_metrics_require_observe_scope(env):
    assert env["client"].get("/v1/metrics", headers=env["headers"]("reader")).status_code == 403
    r = env["client"].get("/v1/metrics", headers=env["headers"]())
    assert r.status_code == 200
    assert "start_http_requests_total" in r.text


def test_body_limit_and_batch_limit(env, usage):
    r = env["client"].post("/v1/telemetry", content=b"a" * 1_048_577, headers=env["headers"]())
    assert r.status_code == 413
    r = env["client"].post("/v1/telemetry", json={"events": [usage] * 101}, headers=env["headers"]())
    assert r.status_code == 422


def test_invalid_window_is_rejected(env):
    assert (
        env["client"]
        .get("/v1/analytics/summary?since=2026-01-01T00:00:00", headers=env["headers"]())
        .status_code
        == 422
    )


def test_p95_matches_powerbi_inclusive_interpolation(env, usage):
    assert post(env, "telemetry", usage).status_code == 201
    other = {
        **usage,
        "event_id": str(uuid4()),
        "provider_request_id": "req_" + uuid4().hex,
        "latency_ms": 200,
    }
    assert post(env, "telemetry", other).status_code == 201
    assert summary(env)["p95_latency_ms"] == 195
