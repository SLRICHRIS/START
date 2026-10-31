"""One controlled pilot task: scripted FAQ baseline versus one explicit model call.

No prompts, answers, API secrets, user IPs or raw provider errors are logged. Trial metadata
is created before the answer is shown and outcome is a separate explicit human report.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import time
import urllib.request
from uuid import uuid4
import hmac
from .core import TASKS, assign_arm, parse_usage, load_rates, estimate_cost_usd, validate_payer
from .ledger import record_trial, now_utc

API_URL = "https://api.openai.com/v1/responses"

class ProviderError(Exception):
    pass


def make_call(model: str, question: str, policy: str, key: str, timeout_seconds: int = 30) -> tuple[dict, str | None]:
    """Official Responses API; explicit single non-streaming text call; no server-side storage."""
    if not key: raise ProviderError("API key absent")
    body = {"model": model, "instructions": (
        "You are a demo assistant for a fictional e-commerce service. Use ONLY the provided fictional policy. "
        "Explain the policy briefly, do not claim that an action was executed, and do not invent pricing or order status. "
        "No medical, personal, or real-customer advice. Fictional policy: " + policy),
        "input": question, "store": False, "max_output_tokens": 220}
    req = urllib.request.Request(API_URL, data=json.dumps(body).encode("utf-8"),
           headers={"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "START-pilot/1"},
           method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            return json.loads(resp.read()), resp.headers.get('x-request-id')
    except Exception as exc:
        # Never propagate raw exception body: provider error messages can include sensitive content.
        raise ProviderError(type(exc).__name__) from None


def response_text(r: dict) -> str:
    chunks = [c.get("text", "") for msg in r.get("output",[]) if msg.get("type")=="message"
              for c in msg.get("content",[]) if c.get("type")=="output_text"]
    return "\n".join(chunks).strip() or "The assistant returned no text."


def run_trial(conn, participant_id: str, secret: str, task_id: str, *,
              live_enabled: bool = False, provider_key: str | None = None,
              model: str = "gpt-6-luna", payer_class: str = "unknown",
              rates_file: str | Path | None = None,
              experiment_id: str = "start_pilot_v1", api_call=make_call) -> tuple[str,str,str]:
    if task_id not in TASKS: raise ValueError("unknown task")
    validate_payer(payer_class)
    task = TASKS[task_id]
    arm = assign_arm(participant_id, secret, experiment_id)
    user_hash = hmac.new(secret.encode(), (experiment_id+":"+participant_id).encode(), "sha256").hexdigest()  # keyed pseudonym
    trial_id = str(uuid4())
    started = now_utc()
    common = dict(trial_id=trial_id, pseudonymous_participant_id=user_hash,
                  experiment_id=experiment_id, task_id=task_id, stakeholder=task["stakeholder"],
                  stage=task["stage"], arm=arm, payer_class=payer_class,
                  payer_evidence="configured_unverified", consent_version="v1",
                  started_at_utc=started, status="success")
    if arm == "baseline":
        common.update(source_class="baseline_no_api", provider=None, model_requested=None,
                      input_tokens=0, output_tokens=0, cached_input_tokens=0,
                      reasoning_output_tokens=0,cache_write_tokens=0,total_tokens=0,estimated_cost_usd="0.00000000",
                      latency_ms=0,completed_at_utc=now_utc())
        record_trial(conn, common)
        return trial_id, arm, task['baseline']
    start = time.monotonic()
    provider_key = provider_key if provider_key is not None else os.environ.get("OPENAI_API_KEY", "")
    if live_enabled and not provider_key:
        raise ProviderError("Live mode requires a configured API key; no attempt was logged")
    if live_enabled:
        try:
            resp, req_id = api_call(model, task["question"], task["policy"], provider_key)
            counts = parse_usage(resp)
            if not isinstance(resp.get("id"), str) or not resp["id"]:
                raise ValueError("Response identifier missing")
        except (ProviderError, ValueError) as exc:
            common.update(status="missing_usage" if isinstance(exc, ValueError) else "api_error",
                          source_class="provider_error", completed_at_utc=now_utc(),
                          latency_ms=int((time.monotonic()-start)*1000), provider="openai", model_requested=model)
            record_trial(conn, common)
            raise
        provenance = "provider_reported"
    else:
        # Deliberately fixture-only: NOT an API request, NOT provider-measured.
        resp = {"id":"fixture-"+trial_id, "model":model,
                "output":[{"type":"message","content":[{"type":"output_text","text":task["baseline"]}]}],
                "usage":{"input_tokens":86, "output_tokens":51, "total_tokens":137,
                         "input_tokens_details":{"cached_tokens":0}, "output_tokens_details":{"reasoning_tokens":0}}}
        req_id=None
        counts=parse_usage(resp)
        provenance="fixture"
    # Apply tariffs only if the provider model and service tier match an explicit rate snapshot.
    actual_model = resp.get("model", model)
    service_tier = resp.get("service_tier", "standard") or "standard"
    price = load_rates(rates_file, actual_model, service_tier) if rates_file else None
    estimated = estimate_cost_usd(counts, price)
    common.update(source_class=provenance, provider="openai" if live_enabled else "fixture",
                  status="success" if not live_enabled or resp.get("status","completed") == "completed" else "incomplete",
                  model_requested=model, model_reported=resp.get("model",model),
                  provider_response_id=resp.get('id'), provider_request_id=req_id,
                  provider_status=resp.get('status','completed'), completed_at_utc=now_utc(),
                  latency_ms=int((time.monotonic()-start)*1000),
                  estimated_cost_usd=estimated, price_book_version=price['rate_book_version'] if price else None,
                  **counts)
    record_trial(conn, common)
    return trial_id, arm, response_text(resp)
