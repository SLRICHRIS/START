import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

from start_api.contracts import GovernanceEvent
from start_sdk import TelemetryClient
from tests.test_api import post, summary


@pytest.fixture
def observation():
    return {
        "event_id": str(uuid4()),
        "occurred_at": datetime.now(UTC).isoformat(),
        "team": "product-ops",
        "service": "example-aggregator",
        "access_route": "third_party",
        "approval_status": "unapproved",
        "approved_budget_status": "exhausted",
        "data_classification": "confidential",
        "allowance_unit": "site_credits",
        "allowance_remaining": "10000",
        "allowance_limit": "10000",
    }


def stats(env, who="a", **params):
    return env["client"].get("/v1/analytics/governance", headers=env["headers"](who), params=params)


def test_unknowns_stay_unknown_and_accounting_is_separate(env, observation):
    assert post(env, "governance", observation).status_code == 201
    data = stats(env).json()
    assert data["observed_uses"] == data["third_party_uses"] == 1
    assert data["known_tokens"] is None
    assert data["known_reported_enterprise_charge_usd"] is None
    assert data["complete_reported_enterprise_charge_usd"] is None
    assert data["usage_coverage"] == data["charge_coverage"] == 0
    assert data["sensitive_unapproved_uses"] == data["external_uses_after_budget_exhaustion"] == 1
    assert data["exhausted_without_approved_fallback"] == 1
    assert data["unknown_funding_uses"] == 1
    assert data["recent_observations"][0]["suggested_action"] == "request_service_approval"
    assert summary(env)["requests"] == 0


def test_zero_charge_requires_evidence_and_does_not_imply_zero_usage(env, observation):
    observation.update(
        enterprise_charge_usd="0",
        charge_reference="trial-invoice-1",
        funding_basis="site_funded_trial",
        funding_reference="trial-terms-v1",
        usage_evidence="producer_reported",
        input_tokens=100,
        output_tokens=20,
    )
    assert post(env, "governance", observation).status_code == 201
    data = stats(env).json()
    assert Decimal(data["complete_reported_enterprise_charge_usd"]) == 0
    assert data["known_tokens"] == 120
    assert data["usage_coverage"] == data["charge_coverage"] == 1
    # Another observation with unknown charge makes the complete total unknown.
    other = {**observation, "event_id": str(uuid4()), "enterprise_charge_usd": None}
    assert post(env, "governance", other).status_code == 201
    data = stats(env).json()
    assert Decimal(data["known_reported_enterprise_charge_usd"]) == 0
    assert data["complete_reported_enterprise_charge_usd"] is None
    assert data["charge_coverage"] == 0.5


def test_governance_scope_isolation_atomicity_and_read_permissions(env, observation):
    assert post(env, "governance", observation, "reader").status_code == 403
    assert post(env, "governance", observation).status_code == 201
    assert post(env, "governance", observation).json()["duplicates"] == 1
    assert stats(env, "reader").json()["observed_uses"] == 1
    assert stats(env, "b").json()["observed_uses"] == 0
    assert stats(env, "demo").json()["observed_uses"] == 0
    assert post(env, "governance", observation, "demo").status_code == 201
    fresh = {**observation, "event_id": str(uuid4())}
    changed = {**observation, "approval_status": "pending"}
    r = env["client"].post("/v1/governance", json={"events": [fresh, changed]}, headers=env["headers"]())
    assert r.status_code == 409
    assert stats(env).json()["observed_uses"] == 1
    assert stats(env, "demo").json()["observed_uses"] == 1
    assert env["client"].get("/v1/analytics/governance").status_code == 401


def test_time_boundaries_and_recent_limit(env, observation):
    now = datetime.now(UTC) - timedelta(minutes=1)
    events = [{**observation, "event_id": str(uuid4()), "occurred_at": now.isoformat()} for _ in range(51)]
    r = env["client"].post("/v1/governance", json={"events": events}, headers=env["headers"]())
    assert r.status_code == 201
    data = stats(env, since=now.isoformat(), until=(now + timedelta(seconds=1)).isoformat()).json()
    assert data["observed_uses"] == 51 and len(data["recent_observations"]) == 50
    assert (
        stats(env, since=(now - timedelta(seconds=1)).isoformat(), until=now.isoformat()).json()[
            "observed_uses"
        ]
        == 0
    )
    assert stats(env, since="2026-01-01T00:00:00").status_code == 422
    future = {**observation, "occurred_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat()}
    assert post(env, "governance", future).status_code == 422


@pytest.mark.parametrize(
    "change",
    [
        {"approval_status": "approved"},
        {"funding_basis": "paid_user_subsidy"},
        {"enterprise_charge_usd": "0"},
        {"model_evidence": "documented"},
        {"data_review_status": "reviewed"},
        {"fallback_approval_status": "approved"},
        {"claimed_provider": "openai"},
        {"allowance_unit": "unknown"},
        {"allowance_unit": "tokens", "allowance_remaining": "1.5"},
        {"allowance_remaining": "10001"},
        {"allowance_remaining": "-1"},
        {"input_tokens": 10},
        {"input_tokens": 10, "output_tokens": 2},
        {"usage_evidence": "provider_reported"},
        {"tenant_id": "other"},
        {"prompt": "PRIVATE_DO_NOT_REFLECT"},
        {"service": "https://example.com?secret=private"},
    ],
)
def test_rejects_unsupported_claims_and_ambiguous_units(observation, change):
    with pytest.raises(ValidationError):
        GovernanceEvent.model_validate({**observation, **change})


@pytest.mark.parametrize(
    "change,action",
    [
        ({"approval_status": "unknown"}, "request_service_approval"),
        ({"data_classification": "internal"}, "request_data_handling_review"),
        ({"data_classification": "public"}, "request_budget_or_approved_fallback"),
        (
            {
                "data_classification": "public",
                "fallback_service": "approved-local",
                "fallback_approval_status": "approved",
                "fallback_reference": "approval-2",
            },
            "request_approved_fallback",
        ),
        (
            {"data_classification": "public", "approved_budget_status": "near_limit"},
            "review_budget_before_exhaustion",
        ),
    ],
)
def test_recommendations_respect_approval_and_review(env, observation, change, action):
    observation.update(approval_status="approved", approval_reference="approval-1")
    observation.update(change)
    assert post(env, "governance", observation).status_code == 201
    assert stats(env).json()["recent_observations"][0]["suggested_action"] == action


def test_sdk_delivers_governance_without_model_credentials(tmp_path, observation):
    received = []

    def accept(request):
        assert request.url.path == "/v1/governance"
        received.append(json.loads(request.content))
        return httpx.Response(201, json={"accepted": 1, "duplicates": 0, "cursor": 1, "data_mode": "live"})

    with TelemetryClient(
        "http://localhost:8000", "test", tmp_path / "spool.sqlite", transport=httpx.MockTransport(accept)
    ) as client:
        client.enqueue("governance", observation)
        assert client.flush() == 1 and client.pending == 0
    assert received[0]["events"][0]["event_id"] == observation["event_id"]
    assert received[0]["events"][0]["input_tokens"] is None


def test_validation_response_omits_accidental_sensitive_content(env, observation):
    r = post(env, "governance", {**observation, "prompt": "PRIVATE_DO_NOT_REFLECT"})
    assert r.status_code == 422 and "PRIVATE_DO_NOT_REFLECT" not in r.text
