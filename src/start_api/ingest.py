import hashlib
import json
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .contracts import RateEvent, UsageEvent
from .database import tenant_lock
from .models import Journey, Outbox, RateCard
from .security import Principal, aware


def payload_hash(event):
    return hashlib.sha256(
        json.dumps(event.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def scoped(model, p: Principal):
    return select(model).where(model.tenant_id == p.tenant_id, model.data_mode == p.data_mode)


def price_usage(s: Session, p: Principal, e: UsageEvent):
    if e.input_tokens is None or e.cached_input_tokens is None or e.cache_write_tokens is None:
        return None, None
    rate = s.scalar(
        scoped(RateCard, p).where(
            RateCard.provider == e.provider,
            RateCard.model == e.model,
            RateCard.service_tier == e.service_tier,
            RateCard.occurred_at <= e.occurred_at,
            or_(RateCard.valid_to.is_(None), RateCard.valid_to > e.occurred_at),
        )
    )
    if rate is None or (e.cache_write_tokens and rate.cache_write_per_million_usd is None):
        return None, None
    uncached = e.input_tokens - e.cached_input_tokens - e.cache_write_tokens
    cost = (
        Decimal(uncached) * rate.input_per_million_usd
        + Decimal(e.cached_input_tokens) * rate.cached_per_million_usd
        + Decimal(e.cache_write_tokens) * (rate.cache_write_per_million_usd or Decimal(0))
        + Decimal(e.output_tokens) * rate.output_per_million_usd
    ) / Decimal(1_000_000)
    return rate.event_id, cost.quantize(Decimal("0.0000000001"), rounding=ROUND_HALF_UP)


def persist_batch(s: Session, p: Principal, events, model, kind: str, max_age: int):
    tenant_lock(s, p.tenant_id, p.data_mode)
    accepted, duplicates = 0, 0
    now = datetime.now(UTC)
    try:
        for event in events:
            digest = payload_hash(event)
            existing = s.get(model, (p.tenant_id, p.data_mode, str(event.event_id)))
            if existing:
                if existing.payload_hash != digest:
                    raise HTTPException(409, "Event identifier already contains a different payload")
                duplicates += 1
                continue
            if not isinstance(event, RateEvent) and (
                event.occurred_at > now + timedelta(minutes=5)
                or event.occurred_at < now - timedelta(days=max_age)
            ):
                raise HTTPException(422, "Event timestamp outside the accepted window")
            if getattr(event, "journey_id", None) and model is not Journey:
                journey = s.scalar(scoped(Journey, p).where(Journey.journey_id == str(event.journey_id)))
                if not journey:
                    raise HTTPException(409, "Create the journey before linked usage or outcomes")
                if event.occurred_at < aware(journey.occurred_at):
                    raise HTTPException(422, "Linked event precedes journey registration")
                if isinstance(event, UsageEvent) and (
                    journey.platform != event.platform or journey.stakeholder != event.stakeholder
                ):
                    raise HTTPException(422, "Linked usage dimensions differ from the journey")
            if isinstance(event, RateEvent):
                overlapping = scoped(RateCard, p).where(
                    RateCard.provider == event.provider,
                    RateCard.model == event.model,
                    RateCard.service_tier == event.service_tier,
                    or_(RateCard.valid_to.is_(None), RateCard.valid_to > event.occurred_at),
                )
                if event.valid_to:
                    overlapping = overlapping.where(RateCard.occurred_at < event.valid_to)
                if s.scalar(overlapping):
                    raise HTTPException(409, "Rate intervals overlap; submit bounded immutable rate versions")
            data = event.model_dump()
            data["event_id"] = str(data["event_id"])
            if data.get("journey_id"):
                data["journey_id"] = str(data["journey_id"])
            if isinstance(event, UsageEvent):
                data["rate_card_id"], data["estimated_cost_usd"] = price_usage(s, p, event)
            row = model(
                **data, tenant_id=p.tenant_id, data_mode=p.data_mode, producer=p.producer, payload_hash=digest
            )
            s.add(row)
            s.flush()
            s.add(
                Outbox(tenant_id=p.tenant_id, data_mode=p.data_mode, event_id=str(event.event_id), kind=kind)
            )
            s.flush()
            accepted += 1
        cursor = (
            s.scalar(
                select(Outbox.sequence)
                .where(Outbox.tenant_id == p.tenant_id, Outbox.data_mode == p.data_mode)
                .order_by(Outbox.sequence.desc())
                .limit(1)
            )
            or 0
        )
        s.commit()
    except IntegrityError:
        s.rollback()
        raise HTTPException(
            409, "A unique business or provider reference already exists; batch rolled back"
        ) from None
    except Exception:
        s.rollback()
        raise
    return {"accepted": accepted, "duplicates": duplicates, "cursor": cursor, "data_mode": p.data_mode}
