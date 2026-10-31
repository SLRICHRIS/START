"""Provider-neutral START pilot contracts and pure analysis functions.

Do not equate provider-report token usage, estimated tariff charges, invoice-paid amounts,
or causal business effects. No end-user prompts or model outputs are logged.
"""
from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import hmac
import json
from pathlib import Path
from typing import Mapping, Any

STAGES = ("Discovery", "Consideration", "Booking", "Fulfilment", "Support", "Retention")
PAYER_CLASSES = ("enterprise_metered", "enterprise_subscription", "vendor_funded", "partner_funded", "consumer_funded", "unknown")
EVIDENCE_CLASSES = ("provider_reported", "fixture", "baseline_no_api", "provider_error")
ARM_NAMES = ("baseline", "ai_assist")
TASKS = {
    "shipping": {"stage": "Consideration", "stakeholder": "Customer",
        "question": "What are the shipping fees for an order of 600 rupees?",
        "policy": "Delivery costs 45 INR for orders below 500 INR; it is free for orders of 500 INR or more.",
        "baseline": "For orders worth ₹500 or more, delivery is free. An order of ₹600 has no delivery fee."},
    "availability": {"stage": "Consideration", "stakeholder": "Customer",
        "question": "Is a 1-litre milk carton available for delivery?",
        "policy": "The example store has 1-litre milk in stock in this imaginary inventory snapshot. Do not imply real-world inventory.",
        "baseline": "In this fictional store's sample inventory, 1-litre milk is in stock."},
    "order_tracking": {"stage": "Fulfilment", "stakeholder": "Customer",
        "question": "My example order X-123 says dispatched. What does this mean?",
        "policy": "Order X-123 is fictional. 'Dispatched' means handed to delivery logistics; arrival time is not known.",
        "baseline": "Dispatched means handed over for delivery. The actual arrival time is not known."},
    "returns": {"stage": "Support", "stakeholder": "Customer",
        "question": "Can I return an unopened product after seven days?",
        "policy": "Unopened non-perishable items can be returned within 14 days in this fictional store. Food and medicine are excluded. Never imply real policies.",
        "baseline": "This fictional store accepts unopened non-perishable returns within 14 days; food and medicine are excluded."},
}


def assign_arm(participant_id: str, assignment_secret: str, experiment_id: str = "start_pilot_v1") -> str:
    """Pre-request deterministic random-like 50/50 allocation; keep secret unchanged per study."""
    if not participant_id.strip() or not assignment_secret:
        raise ValueError("participant identifier and stable study secret required")
    digest = hmac.new(assignment_secret.encode(), (experiment_id + ":" + participant_id).encode(), "sha256").digest()
    return ARM_NAMES[digest[0] % 2]


def parse_usage(response: Mapping[str, Any]) -> dict:
    usage = response.get("usage")
    if not isinstance(usage, dict):
        raise ValueError("Provider response lacks usage; cannot claim measured token quantities")
    def nonnegative_int(x, name):
        if isinstance(x, bool) or not isinstance(x, int) or x < 0:
            raise ValueError(f"Invalid {name}")
        return x
    inp = nonnegative_int(usage.get("input_tokens"), "input_tokens")
    out = nonnegative_int(usage.get("output_tokens"), "output_tokens")
    cached = nonnegative_int((usage.get("input_tokens_details") or {}).get("cached_tokens", 0), "cached_tokens")
    reasoning = nonnegative_int((usage.get("output_tokens_details") or {}).get("reasoning_tokens", 0), "reasoning_tokens")
    cache_write = nonnegative_int((usage.get("input_tokens_details") or {}).get("cache_write_tokens", 0), "cache_write_tokens")
    total = nonnegative_int(usage.get("total_tokens"), "total_tokens")
    if cached > inp or cache_write > inp or cached + cache_write > inp or reasoning > out or total != inp + out:
        raise ValueError("Invalid token component bounds or totals")
    return {"input_tokens": inp, "output_tokens": out, "cached_input_tokens": cached,
            "reasoning_output_tokens": reasoning, "cache_write_tokens": cache_write, "total_tokens": total}


def load_rates(path: str | Path, model: str, service_tier: str = "standard") -> dict | None:
    """Explicit versioned rate snapshot; missing rate means price unknown (never zero)."""
    record = json.loads(Path(path).read_text(encoding="utf-8"))
    for row in record.get("rates", []):
        if row.get("model") == model and row.get("service_tier") == service_tier:
            for key in ("input_usd_per_million", "cached_input_usd_per_million", "output_usd_per_million"):
                x = Decimal(str(row[key]))
                if x < 0:
                    raise ValueError("negative tariff")
            return {**row, "rate_book_version": record["version"], "rate_source": record["source"]}
    return None


def estimate_cost_usd(tokens: Mapping[str, int], rate: dict | None) -> str | None:
    if rate is None:
        return None
    # Cache writes can have a separate tariff depending on TTL; do not silently underprice.
    if tokens.get("cache_write_tokens", 0):
        return None
    inp = tokens["input_tokens"] - tokens["cached_input_tokens"]
    if inp < 0:
        raise ValueError("Cached input exceeds total input")
    price = (Decimal(inp) * Decimal(str(rate["input_usd_per_million"])) +
             Decimal(tokens["cached_input_tokens"]) * Decimal(str(rate["cached_input_usd_per_million"])) +
             Decimal(tokens["output_tokens"]) * Decimal(str(rate["output_usd_per_million"]))) / Decimal(1_000_000)
    return str(price.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP))


def outcome_label(resolved: str) -> int:
    if resolved not in ("yes", "no"):
        raise ValueError("Outcome must be explicitly 'yes' or 'no'")
    return int(resolved == "yes")


def make_text_digest(s: str) -> str:
    return sha256(s.encode("utf-8")).hexdigest()


def validate_payer(payer: str):
    if payer not in PAYER_CLASSES:
        raise ValueError("Unknown payer class")


def aggregate_rows(rows: list[dict]) -> list[dict]:
    """One record per payer x stage x arm x provenance, no joins that multiply requests."""
    groups: dict[tuple, dict] = {}
    for r in rows:
        k = (r["stage"], r["arm"], r["payer_class"], r["source_class"])
        a = groups.setdefault(k, dict(zip(["stage", "arm", "payer_class", "source_class"], k),
                                      trials=0, successful_responses=0, responses_with_usage=0,
                                      input_tokens=0, output_tokens=0, cached_input_tokens=0,
                                      reasoning_output_tokens=0, cache_write_tokens=0, resolved_outcomes=0, completed_outcomes=0,
                                      estimated_cost_usd=Decimal("0"), priced_requests=0))
        a["trials"] += 1
        if r["status"] == "success":
            a["successful_responses"] += 1
        if r["input_tokens"] is not None:
            a["responses_with_usage"] += 1
            for f in ("input_tokens", "output_tokens", "cached_input_tokens", "reasoning_output_tokens", "cache_write_tokens"):
                a[f] += int(r[f])
        if r["resolved"] is not None:
            a["completed_outcomes"] += 1
            a["resolved_outcomes"] += r["resolved"]
        if r["estimated_cost_usd"] is not None:
            a["estimated_cost_usd"] += Decimal(r["estimated_cost_usd"])
            a["priced_requests"] += 1
    for a in groups.values():
        a["estimated_cost_usd"] = str(a["estimated_cost_usd"].quantize(Decimal("0.00000001")))
        a["outcome_rate_among_reported"] = a["resolved_outcomes"] / a["completed_outcomes"] if a["completed_outcomes"] else None
    return sorted(groups.values(), key=lambda r: (r["stage"],r["arm"],r["source_class"]))
