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
        return httpx.Response(201, json={"accepted": 0, "duplicates": 1})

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
