"""Use after your application's existing model call; this file performs no inference."""
from datetime import UTC, datetime
from uuid import uuid4

from start_sdk import TelemetryClient, anthropic_usage, openai_usage


def register_journey(telemetry: TelemetryClient, journey_id: str):
    telemetry.enqueue("journeys", {"event_id": str(uuid4()), "journey_id": journey_id,
        "occurred_at": datetime.now(UTC).isoformat(), "platform": "your-platform", "stakeholder": "patient"})
    telemetry.flush()


def record_existing_result(telemetry: TelemetryClient, result, *, journey_id: str, elapsed_ms: int, provider="openai"):
    # Call this with the completed provider response, never a partial streaming chunk.
    normalize = {"openai": openai_usage, "anthropic": anthropic_usage}[provider]
    telemetry.enqueue("telemetry", {"event_id": str(uuid4()), "occurred_at": datetime.now(UTC).isoformat(),
        "journey_id": journey_id, "platform": "your-platform", "stakeholder": "patient",
        "stakeholder_step": "Booking", "stage": "Booking", "payer": "enterprise_metered",
        "beneficiary": "patient", "latency_ms": elapsed_ms, **normalize(result)})
    telemetry.flush()

