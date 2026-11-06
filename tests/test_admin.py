import os
import stat
import sys
from uuid import uuid4

import pytest
from dotenv import dotenv_values
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from start_api import cli
from start_api.models import APIKey, Tenant


def invoke(env, monkeypatch, *args):
    config = env["config"].model_copy(
        update={"migration_database_url": SecretStr(env["owner"].url.render_as_string(hide_password=False))}
    )
    monkeypatch.setattr(cli, "settings", lambda: config)
    monkeypatch.setattr(sys, "argv", ["start-admin", *map(str, args)])
    cli.main()


def test_admin_init_creates_private_credentials_without_logging_secret(env, monkeypatch, capsys):
    path = env["tmp"] / "private/bootstrap.env"
    invoke(env, monkeypatch, "init", "--name", "Admin integration test", "--mode", "demo", "--out", path)
    values = dotenv_values(path)
    output = capsys.readouterr().out
    assert values["START_API_KEY"] not in output
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    response = env["client"].get(
        "/v1/metadata", headers={"Authorization": "Bearer " + values["START_API_KEY"]}
    )
    assert response.status_code == 200 and response.json()["data_mode"] == "demo"
    with Session(env["owner"]) as session:
        assert session.get(Tenant, values["START_TENANT_ID"]) is not None
        assert session.get(APIKey, values["START_KEY_ID"]).key_hash != values["START_API_KEY"]


def test_admin_rotation_revocation_and_exclusive_output(env, monkeypatch):
    path = env["tmp"] / "private/reader.env"
    producer = "reader-" + uuid4().hex[:12]
    args = (
        "key-create",
        "--tenant",
        env["tenants"][0],
        "--mode",
        "live",
        "--producer",
        producer,
        "--scopes",
        "read",
        "--out",
        path,
    )
    invoke(env, monkeypatch, *args)
    original = path.read_bytes()
    values = dotenv_values(path)
    headers = {"Authorization": "Bearer " + values["START_API_KEY"]}
    assert env["client"].get("/v1/metadata", headers=headers).status_code == 200
    with pytest.raises(FileExistsError):
        invoke(env, monkeypatch, *args)
    assert path.read_bytes() == original
    with Session(env["owner"]) as session:
        assert len(list(session.scalars(select(APIKey).where(APIKey.producer == producer)))) == 1
    invoke(env, monkeypatch, "key-revoke", values["START_KEY_ID"])
    assert env["client"].get("/v1/metadata", headers=headers).status_code == 401


def test_admin_reporting_login_is_read_only_and_scope_bound(env, monkeypatch):
    if env["backend"] != "postgres":
        pytest.skip("Reporting identities require PostgreSQL")
    import psycopg
    from psycopg import sql

    role = "start_bi_admin_test_" + uuid4().hex[:12]
    path = env["tmp"] / "private/reporter.env"
    try:
        invoke(
            env,
            monkeypatch,
            "reporter-create",
            "--tenant",
            env["tenants"][0],
            "--mode",
            "demo",
            "--role",
            role,
            "--out",
            path,
        )
        values = dotenv_values(path)
        url = env["owner"].url.set(
            drivername="postgresql", username=role, password=values["POWERBI_PASSWORD"]
        )
        with psycopg.connect(url.render_as_string(hide_password=False)) as reader:
            assert reader.execute("SHOW default_transaction_read_only").fetchone()[0] == "on"
            assert reader.execute(
                "SELECT reporting.current_tenant(), reporting.current_mode()"
            ).fetchone() == (env["tenants"][0], "demo")
            assert reader.execute("SELECT count(*) FROM reporting.governance").fetchone()[0] == 0
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                reader.execute("SELECT * FROM api_keys")
    finally:
        with env["owner"].begin() as connection:
            connection.exec_driver_sql("DELETE FROM reporting_principals WHERE role_name=%s", (role,))
            with connection.connection.driver_connection.cursor() as cursor:
                exists = cursor.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)).fetchone()
                if exists:
                    cursor.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(role)))
                    cursor.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))
