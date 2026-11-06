"""Exercise a real HTTP server and durable SDK using an isolated SQLite demo database."""

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def run(output=None):
    with tempfile.TemporaryDirectory(prefix="start-smoke-") as tmp:
        private = Path(tmp)
        env = {k: v for k, v in os.environ.items() if not k.startswith("START_")}
        database = "sqlite:///" + str(private / "smoke.sqlite")
        env.update(
            START_ENV_FILE="",
            START_ENV="testing",
            START_DATABASE_URL=database,
            START_MIGRATION_DATABASE_URL=database,
            START_KEY_PEPPER=secrets.token_urlsafe(40),
            START_RATE_LIMIT_PER_MINUTE="10000",
        )
        for command in [
            [sys.executable, "-m", "start_api.cli", "migrate"],
            [
                sys.executable,
                "-m",
                "start_api.cli",
                "init",
                "--name",
                "Isolated smoke demo",
                "--mode",
                "demo",
                "--out",
                str(private / "demo.env"),
            ],
        ]:
            subprocess.run(command, cwd=ROOT, env=env, check=True, stdout=subprocess.DEVNULL)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "start_api.app:create_app",
                "--factory",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--no-access-log",
            ],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            token = dotenv_values(private / "demo.env")["START_API_KEY"]
            credential_path = private / "network.env"
            credential_path.write_text(f"START_API_URL={url}\nSTART_API_KEY={token}\n")
            credential_path.chmod(0o600)
            with httpx.Client(
                base_url=url, headers={"Authorization": "Bearer " + token}, trust_env=False, timeout=10
            ) as http:
                deadline = time.monotonic() + 15
                while True:
                    try:
                        r = http.get("/health/ready")
                        if r.status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    if time.monotonic() >= deadline:
                        raise RuntimeError("Local API failed to start")
                    time.sleep(0.1)
                # Load the demo generator as a file to exercise its delivered entry point.
                import importlib.util

                spec = importlib.util.spec_from_file_location("start_demo", ROOT / "scripts/seed_demo.py")
                demo = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(demo)
                demo.seed(credential_path, 100, str(private / "spool.sqlite"))
                r = http.get("/v1/analytics/summary")
                r.raise_for_status()
                summary = r.json()
                assert summary["data_mode"] == "demo"
                assert summary["eligible_journeys"] == 100
                assert summary["requests"] >= 100
                assert summary["unpriced_requests"] > 0
                stages = http.get("/v1/analytics/stages").json()["rows"]
                assert sum(row["requests"] for row in stages) == summary["requests"]
                governance_response = http.get("/v1/analytics/governance")
                governance_response.raise_for_status()
                governance = governance_response.json()
                assert governance["observed_uses"] == 4
                assert governance["known_tokens"] is None
                assert governance["complete_reported_enterprise_charge_usd"] is None
                assert governance["external_uses_after_budget_exhaustion"] == 2
                assert governance["exhausted_without_approved_fallback"] == 1
                first_id = None
                with http.stream("GET", "/v1/stream") as stream:
                    stream.raise_for_status()
                    for line in stream.iter_lines():
                        if line.startswith("id: "):
                            first_id = int(line.removeprefix("id: "))
                            break
                assert first_id is not None
                resumed = None
                with http.stream("GET", "/v1/stream", headers={"Last-Event-ID": str(first_id)}) as stream:
                    stream.raise_for_status()
                    for line in stream.iter_lines():
                        if line.startswith("id: "):
                            resumed = int(line.removeprefix("id: "))
                            break
                assert resumed > first_id
                load_spec = importlib.util.spec_from_file_location(
                    "start_load", ROOT / "scripts/load_check.py"
                )
                load = importlib.util.module_from_spec(load_spec)
                load_spec.loader.exec_module(load)
                load_result = load.measure(url, token, requests=200, concurrency=8)
                assert http.get("/v1/analytics/summary").json()["requests"] == summary["requests"] + 200
                record = {
                    "status": "passed",
                    "backend": "isolated SQLite demo; not a PostgreSQL acceptance run",
                    "transport": "real loopback HTTP",
                    "events": summary["requests"],
                    "journeys": summary["eligible_journeys"],
                    "stream_replay": "passed",
                    "summary": summary,
                    "stages": stages,
                    "governance": governance,
                    "bounded_load": load_result,
                }
                if output:
                    path = Path(output)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(json.dumps(record, indent=2) + "\n")
                print(
                    f"HTTP/SDK smoke passed: {summary['requests']} demo requests, 100 eligible journeys, stream replay verified"
                )
                return record
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    run(parser.parse_args().output)
