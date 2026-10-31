from datetime import UTC, datetime
from decimal import Decimal
from math import floor

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from .ingest import scoped
from .models import Inference, Journey, Outcome
from .security import Principal, aware


def usage_window(p, since, until):
    return scoped(Inference, p).where(Inference.occurred_at >= since, Inference.occurred_at < until)


def usage_stats(s: Session, p: Principal, since: datetime, until: datetime):
    q = usage_window(p, since, until).subquery()
    r = (
        s.execute(
            select(
                func.count().label("requests"),
                func.count(q.c.input_tokens).label("requests_with_usage"),
                func.count(q.c.estimated_cost_usd).label("priced_requests"),
                func.sum(q.c.input_tokens + q.c.output_tokens).label("known_tokens"),
                func.sum(q.c.estimated_cost_usd).label("known_estimated_cost_usd"),
                func.sum(case((q.c.status == "error", 1), else_=0)).label("errors"),
                func.max(q.c.ingested_at).label("latest_ingested_at"),
                func.max(q.c.occurred_at).label("latest_occurred_at"),
            )
        )
        .mappings()
        .one()
    )
    n = r["requests"]
    p95 = None
    if n:
        position = 0.95 * (n - 1)
        lower = floor(position)
        adjacent = list(s.scalars(select(q.c.latency_ms).order_by(q.c.latency_ms).offset(lower).limit(2)))
        p95 = adjacent[0] + (adjacent[-1] - adjacent[0]) * (position - lower)
    unpriced = n - r["priced_requests"]
    known = r["known_estimated_cost_usd"] or Decimal("0")
    cohort = scoped(Journey, p).where(Journey.occurred_at >= since, Journey.occurred_at < until).subquery()
    denominator = s.scalar(select(func.count()).select_from(cohort))
    outcomes = (
        scoped(Outcome, p)
        .where(Outcome.journey_id.in_(select(cohort.c.journey_id)), Outcome.occurred_at < until)
        .subquery()
    )
    observed, booked = s.execute(
        select(func.count(), func.sum(case((outcomes.c.booked.is_(True), 1), else_=0))).select_from(outcomes)
    ).one()
    return {
        "data_mode": p.data_mode,
        "since": since,
        "until_exclusive": until,
        "requests": n,
        "requests_with_usage": r["requests_with_usage"],
        "known_tokens": r["known_tokens"],
        "usage_coverage": r["requests_with_usage"] / n if n else None,
        "priced_requests": r["priced_requests"],
        "unpriced_requests": unpriced,
        "pricing_coverage": r["priced_requests"] / n if n else None,
        "known_estimated_cost_usd": str(known),
        "complete_estimated_cost_usd": str(known) if not unpriced else None,
        "error_rate": (r["errors"] or 0) / n if n else None,
        "p95_latency_ms": p95,
        "latest_ingested_at": r["latest_ingested_at"],
        "latest_occurred_at": r["latest_occurred_at"],
        "ingest_idle_seconds": (datetime.now(UTC) - aware(r["latest_ingested_at"])).total_seconds()
        if r["latest_ingested_at"]
        else None,
        "eligible_journeys": denominator,
        "journeys_with_final_outcome": observed,
        "reported_bookings": booked or 0,
        "booking_rate_all_eligible": (booked or 0) / denominator if denominator else None,
        "outcome_coverage": observed / denominator if denominator else None,
        "interpretation": "Observed telemetry and registered journey outcomes; no causal effect is asserted.",
    }


def stages(s: Session, p, since, until):
    q = usage_window(p, since, until).subquery()
    rows = [
        dict(r)
        for r in s.execute(
            select(
                q.c.stage,
                q.c.stakeholder,
                q.c.payer,
                func.count().label("requests"),
                func.sum(q.c.input_tokens + q.c.output_tokens).label("known_tokens"),
                func.count(q.c.estimated_cost_usd).label("priced_requests"),
                func.sum(q.c.estimated_cost_usd).label("known_estimated_cost_usd"),
            )
            .group_by(q.c.stage, q.c.stakeholder, q.c.payer)
            .order_by(q.c.stage, q.c.stakeholder, q.c.payer)
        ).mappings()
    ]
    for row in rows:
        value = row["known_estimated_cost_usd"]
        row["known_estimated_cost_usd"] = str(value) if value is not None else None
    return rows
