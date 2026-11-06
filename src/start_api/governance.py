"""Observed usage governance, kept separate from inference and invoice accounting."""

from sqlalchemy import and_, case, func, select

from .ingest import scoped
from .models import GovernanceObservation as G


def flags():
    external = G.access_route.in_(["third_party", "consumer_chat"])
    return {
        "third_party_uses": G.access_route == "third_party",
        "explicitly_unapproved_uses": G.approval_status == "unapproved",
        "approval_unknown_uses": G.approval_status == "unknown",
        "sensitive_unapproved_uses": and_(
            G.approval_status == "unapproved", G.data_classification.in_(["confidential", "restricted"])
        ),
        "external_uses_after_budget_exhaustion": and_(external, G.approved_budget_status == "exhausted"),
        "exhausted_without_approved_fallback": and_(
            G.approved_budget_status == "exhausted", G.fallback_approval_status != "approved"
        ),
        "unknown_funding_uses": G.funding_basis == "unknown",
        "uses_with_usage": G.input_tokens.is_not(None),
        "uses_with_charge_evidence": G.enterprise_charge_usd.is_not(None),
    }


def next_action(row):
    if row.approval_status != "approved":
        return "request_service_approval"
    if row.data_classification != "public" and row.data_review_status != "reviewed":
        return "request_data_handling_review"
    if row.approved_budget_status == "exhausted":
        return (
            "request_approved_fallback"
            if row.fallback_approval_status == "approved"
            else "request_budget_or_approved_fallback"
        )
    if row.approved_budget_status == "near_limit":
        return "review_budget_before_exhaustion"
    return "monitor_reported_use"


def governance_stats(s, p, since, until):
    conditions = [
        G.tenant_id == p.tenant_id,
        G.data_mode == p.data_mode,
        G.occurred_at >= since,
        G.occurred_at < until,
    ]
    row = dict(
        s.execute(
            select(
                func.count().label("observed_uses"),
                *[
                    func.coalesce(func.sum(case((predicate, 1), else_=0)), 0).label(name)
                    for name, predicate in flags().items()
                ],
                func.sum(G.input_tokens + G.output_tokens).label("known_tokens"),
                func.sum(G.enterprise_charge_usd).label("known_reported_enterprise_charge_usd"),
            ).where(*conditions)
        )
        .mappings()
        .one()
    )
    n = row["observed_uses"]
    charge = row["known_reported_enterprise_charge_usd"]
    row["known_reported_enterprise_charge_usd"] = str(charge) if charge is not None else None
    row["usage_coverage"] = row["uses_with_usage"] / n if n else None
    row["charge_coverage"] = row["uses_with_charge_evidence"] / n if n else None
    row["complete_reported_enterprise_charge_usd"] = (
        str(charge) if n and row["uses_with_charge_evidence"] == n else None
    )
    recent = list(
        s.scalars(
            scoped(G, p)
            .where(G.occurred_at >= since, G.occurred_at < until)
            .order_by(G.occurred_at.desc(), G.event_id)
            .limit(50)
        )
    )
    recent_rows = []
    for item in recent:
        data = {
            c.name: getattr(item, c.name)
            for c in G.__table__.columns
            if c.name not in {"tenant_id", "payload_hash"}
        }
        for field in ["allowance_remaining", "allowance_limit", "enterprise_charge_usd"]:
            if data[field] is not None:
                data[field] = str(data[field])
        data["suggested_action"] = next_action(item)
        recent_rows.append(data)
    return {
        "data_mode": p.data_mode,
        "since": since,
        "until_exclusive": until,
        **row,
        "recent_observations": recent_rows,
        "recent_limit": 50,
        "interpretation": (
            "Only submitted service-use observations are measured. Missing activity is unknown. "
            "Post-exhaustion use is an association, not evidence of causation. "
            "Approval and funding are producer claims backed by reference IDs, not independent verification. "
            "Charges are a separate observation ledger; do not add them to inference estimates or invoices."
        ),
    }
