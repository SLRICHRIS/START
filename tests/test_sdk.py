import httpx
import pytest

from start_sdk import TelemetryClient, anthropic_usage, openai_usage


def test_spool_survives_restart_and_retains_failed_delivery(tmp_path, usage):
    path = tmp_path / "private/spool.sqlite"
    with TelemetryClient("http://localhost:8000", "test-credential", path) as c:
        c.enqueue("telemetry", usage)
        assert c.pending == 1

    def fail(request):
        raise httpx.ConnectError("offline")

    with TelemetryClient(
        "http://localhost:8000", "test-credential", path, transport=httpx.MockTransport(fail)
    ) as c:
        with pytest.raises(httpx.ConnectError):
            c.flush(attempts=1)
        assert c.pending == 1
    sent = []

    def ack(request):
        sent.append(request.content)
        return httpx.Response(201, json={"accepted": 0, "duplicates": 1, "cursor": 1, "data_mode": "live"})

    with TelemetryClient(
        "http://localhost:8000", "test-credential", path, transport=httpx.MockTransport(ack)
    ) as c:
        assert c.flush() == 1
        assert c.pending == 0
    assert usage["event_id"].encode() in sent[0]
    assert b"test-credential" not in path.read_bytes()


def test_spool_applies_backpressure(tmp_path, usage):
    with TelemetryClient("http://localhost:8000", "test", tmp_path / "spool.sqlite", max_pending=1) as c:
        c.enqueue("telemetry", usage)
        c.enqueue("telemetry", usage)
        from uuid import uuid4

        with pytest.raises(BufferError):
            c.enqueue("telemetry", {**usage, "event_id": str(uuid4())})


def test_sdk_does_not_forward_credentials_to_cleartext_remote(tmp_path):
    with pytest.raises(ValueError):
        TelemetryClient("http://example.com", "secret", tmp_path / "spool.sqlite")


def test_provider_adapters_normalize_cache_and_exclude_content():
    a = openai_usage(
        {
            "id": "resp_test",
            "model": "configured-model",
            "output": [{"text": "SENSITIVE"}],
            "usage": {
                "input_tokens": 100,
                "output_tokens": 20,
                "total_tokens": 120,
                "input_tokens_details": {"cached_tokens": 30},
                "output_tokens_details": {"reasoning_tokens": 10},
            },
        }
    )
    assert a["input_tokens"] == 100 and a["output_tokens"] == 20
    assert "SENSITIVE" not in str(a)
    b = anthropic_usage(
        {
            "id": "msg_test",
            "model": "configured-model",
            "usage": {
                "input_tokens": 50,
                "output_tokens": 20,
                "cache_read_input_tokens": 100,
                "cache_creation_input_tokens": 40,
            },
        }
    )
    assert b["input_tokens"] == 190
    assert b["reasoning_output_tokens"] is None


def test_adapter_rejects_impossible_totals_and_missing_usage():
    with pytest.raises(ValueError):
        openai_usage(
            {"model": "test", "usage": {"input_tokens": 10, "output_tokens": 10, "total_tokens": 21}}
        )
    with pytest.raises(ValueError):
        anthropic_usage({"model": "test"})


@pytest.mark.parametrize(
    "endpoint,credential",
    [("https://other.example", "test-credential"), ("http://localhost:8000", "other-credential")],
)
def test_spool_cannot_cross_endpoint_or_credential(tmp_path, usage, endpoint, credential):
    path = tmp_path / "spool.sqlite"
    with TelemetryClient("http://localhost:8000", "test-credential", path) as client:
        client.enqueue("telemetry", usage)
    with pytest.raises(ValueError, match="Spool belongs"):
        TelemetryClient(endpoint, credential, path)
    with TelemetryClient("http://localhost:8000", "test-credential", path) as client:
        assert client.pending == 1


def test_legacy_pending_spool_is_preserved_without_silent_rebinding(tmp_path, usage):
    import json
    import sqlite3

    path = tmp_path / "legacy.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE pending(kind TEXT,event_id TEXT,payload TEXT,PRIMARY KEY(kind,event_id))")
        db.execute("INSERT INTO pending VALUES (?,?,?)", ("telemetry", usage["event_id"], json.dumps(usage)))
    with pytest.raises(ValueError, match="Legacy unbound"):
        TelemetryClient("http://localhost:8000", "different-credential", path)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT count(*) FROM pending").fetchone()[0] == 1


@pytest.mark.parametrize(
    "change",
    [
        {"accepted": -1, "duplicates": 2},
        {"accepted": True},
        {"cursor": -1},
        {"data_mode": "demo"},
        {"accepted": 0},
        {"extra": "not-allowed"},
    ],
)
def test_malformed_acknowledgement_never_deletes_queued_events(tmp_path, usage, change):
    from start_api.security import new_key

    def reply(request):
        body = {"accepted": 1, "duplicates": 0, "cursor": 1, "data_mode": "live", **change}
        return httpx.Response(201, json=body)

    with TelemetryClient(
        "http://localhost:8000",
        new_key("live"),
        tmp_path / "spool.sqlite",
        transport=httpx.MockTransport(reply),
    ) as client:
        client.enqueue("telemetry", usage)
        with pytest.raises(ValueError):
            client.flush(attempts=1)
        assert client.pending == 1


@pytest.mark.parametrize("header", ["not-a-date", "NaN", "inf", "-5", "999999999"])
def test_retry_after_is_bounded_and_delivery_recovers(tmp_path, usage, monkeypatch, header):
    from start_sdk import client as sdk

    sleeps, calls = [], []
    monkeypatch.setattr(sdk.time, "sleep", sleeps.append)
    monkeypatch.setattr(sdk.random, "uniform", lambda *args: 0)

    def reply(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(429, headers={"Retry-After": header})
        return httpx.Response(201, json={"accepted": 1, "duplicates": 0, "cursor": 1, "data_mode": "live"})

    with TelemetryClient(
        "http://localhost:8000", "test", tmp_path / "spool.sqlite", transport=httpx.MockTransport(reply)
    ) as client:
        client.enqueue("telemetry", usage)
        assert client.flush(attempts=2) == 1
        assert client.pending == 0
    assert len(sleeps) == 1 and 0 <= sleeps[0] <= 30


def test_http_date_retry_after():
    from datetime import UTC, datetime, timedelta
    from email.utils import format_datetime

    from start_sdk.client import retry_delay

    value = format_datetime(datetime.now(UTC) + timedelta(seconds=20), usegmt=True)
    assert 0 < retry_delay(value, 0) <= 20
