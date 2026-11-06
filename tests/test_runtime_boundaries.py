import asyncio

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout

from start_api.app import RequestBoundary


@pytest.mark.parametrize(
    "mode,expected", [("slow", 408), ("large", 413), ("normal", 200), ("disconnect", None)]
)
def test_body_limits_cover_trickled_uploads_and_disconnects(mode, expected):
    sent, reached = [], []

    async def run():
        async def app(scope, receive, send):
            reached.append(await receive())
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        calls = 0

        async def receive():
            nonlocal calls
            calls += 1
            if mode == "disconnect":
                return {"type": "http.disconnect"}
            if mode == "slow":
                await asyncio.sleep(0.02)
                return {"type": "http.request", "body": b"x", "more_body": True}
            return {"type": "http.request", "body": b"x" * (11 if mode == "large" else 2), "more_body": False}

        async def send(message):
            sent.append(message)

        await RequestBoundary(app, 10, timeout_seconds=0.03)(
            {"type": "http", "method": "POST"}, receive, send
        )
        if mode == "slow":
            assert calls >= 2  # A trickle does not reset the total upload deadline.

    asyncio.run(run())
    if expected is None:
        assert not sent and not reached
    else:
        assert sent[0]["status"] == expected
        assert b"x-request-id" in dict(sent[0]["headers"])
        assert bool(reached) == (expected == 200)


@pytest.mark.parametrize(
    "exception",
    [OperationalError("private-dsn", {}, Exception("private-password")), PoolTimeout("private-dsn")],
)
def test_transient_database_failure_is_retryable_and_redacted(env, monkeypatch, exception):
    def unavailable(*args, **kwargs):
        raise exception

    monkeypatch.setattr(env["client"].app.state.engine, "connect", unavailable)
    r = env["client"].get("/v1/metadata", headers=env["headers"]())
    assert r.status_code == 503 and r.headers["Retry-After"] == "5"
    assert "private-" not in r.text
    assert r.json()["request_id"] == r.headers["x-request-id"]
