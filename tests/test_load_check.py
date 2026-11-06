import importlib.util
from pathlib import Path

import httpx
import pytest

PATH = Path(__file__).resolve().parents[1] / "scripts/load_check.py"
SPEC = importlib.util.spec_from_file_location("load_check", PATH)
load = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(load)


def test_live_scope_load_check_refuses_before_any_write():
    writes = []

    def response(request):
        if request.method == "POST":
            writes.append(request)
        return httpx.Response(200, json={"data_mode": "live"})

    with pytest.raises(ValueError, match="demo credentials"):
        load.measure("http://localhost:8000", "test", requests=5, transport=httpx.MockTransport(response))
    assert not writes


def test_demo_load_checks_each_acknowledgement():
    writes = []

    def response(request):
        if request.method == "GET":
            return httpx.Response(200, json={"data_mode": "demo"})
        writes.append(request)
        return httpx.Response(201, json={"accepted": 1, "duplicates": 0, "cursor": 1, "data_mode": "demo"})

    record = load.measure(
        "http://localhost:8000", "test", requests=10, concurrency=2, transport=httpx.MockTransport(response)
    )
    assert len(writes) == record["requests"] == 10
    assert record["errors"] == 0 and record["p95_ms"] >= record["p50_ms"]
    assert record["max_p95_ms"] is None


@pytest.mark.parametrize(
    "change", [{"requests": 0}, {"concurrency": 33}, {"max_p95_ms": float("nan")}, {"max_p95_ms": -1}]
)
def test_load_limits_reject_invalid_settings_before_network(change):
    with pytest.raises(ValueError):
        load.measure("http://localhost:8000", "test", **change)
