"""Normalize existing provider results. These adapters do not call a model or retain text."""


def _mapping(response):
    return response.model_dump() if hasattr(response, "model_dump") else response


def _count(value, name):
    if type(value) is not int or value < 0:
        raise ValueError(f"Invalid provider counter: {name}")
    return value


def openai_usage(response):
    response = _mapping(response)
    u = response.get("usage")
    if not isinstance(u, dict):
        raise ValueError("Provider returned no usage; record unreported usage explicitly")
    # Responses API; chat-completions aliases are supported for existing integrations.
    inp = _count(u.get("input_tokens", u.get("prompt_tokens")), "input_tokens")
    out = _count(u.get("output_tokens", u.get("completion_tokens")), "output_tokens")
    detail_in = u.get("input_tokens_details") or u.get("prompt_tokens_details") or {}
    detail_out = u.get("output_tokens_details") or u.get("completion_tokens_details") or {}
    cached = _count(detail_in.get("cached_tokens", 0), "cached_tokens")
    reasoning = detail_out.get("reasoning_tokens")
    if reasoning is not None:
        reasoning = _count(reasoning, "reasoning_tokens")
    if cached > inp or (reasoning is not None and reasoning > out):
        raise ValueError("Provider usage subset bounds are inconsistent")
    if u.get("total_tokens") is not None and _count(u["total_tokens"], "total_tokens") != inp + out:
        raise ValueError("Provider total does not reconcile")
    return {
        "provider": "openai",
        "model": response["model"],
        "provider_request_id": response.get("id"),
        "status": "success" if response.get("status", "completed") == "completed" else "incomplete",
        "usage_evidence": "provider_reported",
        "input_tokens": inp,
        "output_tokens": out,
        "cached_input_tokens": cached,
        "cache_write_tokens": 0,
        "reasoning_output_tokens": reasoning,
        "service_tier": response.get("service_tier") or "standard",
    }


def anthropic_usage(response):
    response = _mapping(response)
    u = response.get("usage")
    if not isinstance(u, dict):
        raise ValueError("Provider returned no usage")
    uncached = _count(u.get("input_tokens"), "input_tokens")
    cached = _count(u.get("cache_read_input_tokens", 0), "cache_read_input_tokens")
    writes = _count(u.get("cache_creation_input_tokens", 0), "cache_creation_input_tokens")
    return {
        "provider": "anthropic",
        "model": response["model"],
        "provider_request_id": response.get("id"),
        "status": "incomplete" if response.get("stop_reason") == "max_tokens" else "success",
        "usage_evidence": "provider_reported",
        "input_tokens": uncached + cached + writes,
        "output_tokens": _count(u.get("output_tokens"), "output_tokens"),
        "cached_input_tokens": cached,
        "cache_write_tokens": writes,
        "reasoning_output_tokens": None,
        "service_tier": "standard",
    }
