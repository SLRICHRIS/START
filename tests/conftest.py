import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from start_api.app import create_app
from start_api.config import Settings
from start_api.database import make_engine
from start_api.models import APIKey, Base, SchemaVersion, Tenant
from start_api.security import SCOPES, key_hash, new_key

PEPPER = "test-only-pepper-not-a-production-secret-0123456789"


@pytest.fixture(params=["sqlite", "postgres"])
def env(request, tmp_path):
    backend = request.param
    admin_url = os.getenv("TEST_POSTGRES_ADMIN_URL")
    app_url = os.getenv("TEST_POSTGRES_APP_URL")
    if backend == "postgres" and not (admin_url and app_url):
        pytest.skip("PostgreSQL integration URLs not configured; CI supplies isolated services")
    database = app_url if backend == "postgres" else "sqlite:///" + str(tmp_path / "start.sqlite")
    owner = make_engine(admin_url if backend == "postgres" else database)
    if backend == "sqlite":
        Base.metadata.create_all(owner)
        with Session(owner) as s:
            s.add(SchemaVersion(name="schema", value="1"))
            s.commit()
    config = Settings(
        _env_file=None,
        env="testing",
        database_url=database,
        key_pepper=PEPPER,
        enable_docs=True,
        redis_url=os.getenv("TEST_REDIS_URL") if backend == "postgres" else None,
        rate_limit_per_minute=100_000,
    )
    tenants = [str(uuid4()), str(uuid4())]
    tokens, key_ids = {}, {}
    with Session(owner) as s:
        for tenant in tenants:
            s.add(Tenant(id=tenant, name="isolated-test"))
        for name, tenant, mode, scopes in [
            ("a", tenants[0], "live", SCOPES),
            ("b", tenants[1], "live", SCOPES),
            ("demo", tenants[0], "demo", SCOPES),
            ("reader", tenants[0], "live", {"read"}),
        ]:
            token, kid = new_key(mode), uuid4().hex[:24]
            tokens[name], key_ids[name] = token, kid
            s.add(
                APIKey(
                    id=kid,
                    tenant_id=tenant,
                    data_mode=mode,
                    producer="test-producer",
                    key_hash=key_hash(token, PEPPER),
                    scopes=sorted(scopes),
                    expires_at=datetime.now(UTC) + timedelta(hours=1),
                )
            )
        s.commit()
    with TestClient(create_app(config), raise_server_exceptions=False) as client:
        yield {
            "client": client,
            "config": config,
            "owner": owner,
            "tokens": tokens,
            "key_ids": key_ids,
            "tenants": tenants,
            "backend": backend,
            "tmp": tmp_path,
            "headers": lambda who="a": {"Authorization": "Bearer " + tokens[who]},
        }
    owner.dispose()


@pytest.fixture
def usage():
    return {
        "event_id": str(uuid4()),
        "occurred_at": datetime.now(UTC).isoformat(),
        "platform": "test-platform",
        "stakeholder": "patient",
        "stakeholder_step": "Booking",
        "stage": "Booking",
        "payer": "enterprise_metered",
        "beneficiary": "patient",
        "provider": "test-provider",
        "model": "test-model",
        "service_tier": "standard",
        "provider_request_id": "req_" + uuid4().hex,
        "status": "success",
        "usage_evidence": "producer_reported",
        "input_tokens": 1000,
        "output_tokens": 200,
        "cached_input_tokens": 400,
        "cache_write_tokens": 100,
        "reasoning_output_tokens": 50,
        "latency_ms": 100,
    }


@pytest.fixture
def rate():
    return {
        "event_id": str(uuid4()),
        "occurred_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
        "valid_to": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
        "provider": "test-provider",
        "model": "test-model",
        "input_per_million_usd": "2",
        "cached_per_million_usd": "0.5",
        "cache_write_per_million_usd": "4",
        "output_per_million_usd": "8",
        "source_reference": "TEST_ILLUSTRATION_NOT_MARKET_PRICES",
    }
