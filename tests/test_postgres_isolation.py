import secrets
from datetime import datetime

import pytest
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from start_api.models import ReportingPrincipal
from tests.test_api import post


def test_powerbi_login_cannot_change_tenant_or_mode(env, usage):
    if env["backend"] != "postgres":
        pytest.skip("Database-role isolation requires PostgreSQL")
    assert post(env, "telemetry", usage).status_code == 201
    assert post(env, "telemetry", {**usage}, "demo").status_code == 201
    observation = {
        "event_id": usage["event_id"],
        "occurred_at": usage["occurred_at"],
        "team": "test-team",
        "service": "test-service",
        "access_route": "third_party",
        "approval_status": "unapproved",
        "data_classification": "restricted",
        "approved_budget_status": "exhausted",
    }
    for who in ["a", "b", "demo"]:
        assert post(env, "governance", observation, who).status_code == 201
    role, password = "start_bi_test_" + secrets.token_hex(8), secrets.token_urlsafe(24)
    with env["owner"].begin() as conn:
        with conn.connection.driver_connection.cursor() as cur:
            cur.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOBYPASSRLS").format(
                    sql.Identifier(role), sql.Literal(password)
                )
            )
            cur.execute(sql.SQL("GRANT start_reporter TO {}").format(sql.Identifier(role)))
    with Session(env["owner"]) as s:
        s.add(ReportingPrincipal(role_name=role, tenant_id=env["tenants"][0], data_mode="live"))
        s.commit()
    engine = create_engine(env["owner"].url.set(username=role, password=password))
    try:
        with engine.connect() as c:
            assert c.scalar(text("SELECT count(*) FROM reporting.usage")) == 1
            assert c.scalar(text("SELECT count(*) FROM reporting.governance")) == 1
            observed = c.execute(text("SELECT * FROM reporting.governance")).mappings().one()
            assert observed["sensitive_unapproved"] == observed["external_after_exhaustion"] == 1
            assert observed["suggested_action"] == "request_service_approval"
            c.execute(
                text(
                    "SELECT set_config('start.tenant_id', :other,true), set_config('start.data_mode','demo',true)"
                ),
                {"other": env["tenants"][1]},
            )
            assert c.scalar(text("SELECT count(*) FROM reporting.usage")) == 1
            assert c.scalar(text("SELECT min(data_mode) FROM reporting.usage")) == "live"
            assert c.scalar(text("SELECT count(*) FROM reporting.governance")) == 1
            assert c.scalar(text("SELECT min(data_mode) FROM reporting.governance")) == "live"
            for zone in ["Pacific/Kiritimati", "Pacific/Honolulu"]:
                c.execute(text("SELECT set_config('TimeZone',:zone,true)"), {"zone": zone})
                assert (
                    c.scalar(text("SELECT usage_date FROM reporting.usage"))
                    == datetime.fromisoformat(usage["occurred_at"]).date()
                )
        with engine.connect() as c, pytest.raises(ProgrammingError):
            c.execute(text("SELECT * FROM public.api_keys"))
        with engine.connect() as c, pytest.raises(ProgrammingError):
            c.execute(text("DELETE FROM public.inference_events"))
        with engine.connect() as c, pytest.raises(ProgrammingError):
            c.execute(text("DELETE FROM public.governance_observations"))
    finally:
        engine.dispose()
        with env["owner"].begin() as conn:
            conn.execute(text("DELETE FROM reporting_principals WHERE role_name=:role"), {"role": role})
            with conn.connection.driver_connection.cursor() as cur:
                cur.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(role)))
                cur.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))
