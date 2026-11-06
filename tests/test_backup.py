import hashlib
import json
import os
from unittest.mock import Mock

import pytest

from start_api.backup import create_archive, verify_archive


def test_archive_tamper_is_detected(tmp_path):
    path = tmp_path / "backup.dump"
    data = b"PGDMP" + b"test-archive-body"
    path.write_bytes(data)
    path.with_suffix(".dump.json").write_text(
        json.dumps({"format_version": 1, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    )
    assert verify_archive(path)["bytes"] == len(data)
    path.write_bytes(data + b"tampered")
    with pytest.raises(ValueError, match="checksum"):
        verify_archive(path)


def test_failed_dump_never_publishes_or_replaces_archive(tmp_path, monkeypatch):
    import start_api.backup as module

    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kwargs: Mock(returncode=1))
    path = tmp_path / "failed.dump"
    with pytest.raises(RuntimeError, match="pg_dump"):
        create_archive(path, [])
    assert not list(tmp_path.iterdir())
    path.write_bytes(b"existing-backup")
    with pytest.raises(FileExistsError):
        create_archive(path, [])
    assert path.read_bytes() == b"existing-backup"


@pytest.mark.postgres
def test_snapshot_backup_restores_all_facts_and_row_policies(tmp_path, env, usage):
    """Use PostgreSQL's own matching client tools inside the CI service container."""
    import subprocess
    import time
    from pathlib import Path
    from uuid import uuid4

    import psycopg
    from psycopg import sql
    from sqlalchemy.engine import make_url

    from start_api.models import Base

    source = os.getenv("TEST_POSTGRES_ADMIN_URL")
    app_source = os.getenv("TEST_POSTGRES_APP_URL")
    container = os.getenv("TEST_POSTGRES_CONTAINER")
    if not (source and app_source and container):
        pytest.skip("Recovery rehearsal requires isolated PostgreSQL and its matching client container")
    if env["backend"] != "postgres":
        pytest.skip("Recovery integration uses the PostgreSQL fixture")
    from tests.test_api import post

    assert post(env, "telemetry", usage).status_code == 201
    observation = {
        "event_id": str(uuid4()),
        "occurred_at": usage["occurred_at"],
        "team": "recovery-test",
        "service": "recovery-demo",
    }
    assert post(env, "governance", observation).status_code == 201
    started = time.perf_counter()
    owner = make_url(source)
    source_dsn = owner.set(drivername="postgresql").render_as_string(hide_password=False)
    target = "start_recovery_" + uuid4().hex[:16]
    tables = sorted(Base.metadata.tables)
    scoped = {
        "journeys",
        "inference_events",
        "outcome_events",
        "rate_cards",
        "invoice_lines",
        "event_outbox",
        "governance_observations",
    }
    created = False
    with psycopg.connect(source_dsn, autocommit=True) as admin:
        try:
            admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(target)))
            created = True
            with psycopg.connect(source_dsn) as snapshot:
                snapshot.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                snapshot_id = snapshot.execute("SELECT pg_export_snapshot()").fetchone()[0]
                snapshot.execute("SET TIME ZONE 'UTC'")

                def fingerprints(connection):
                    return {
                        table: connection.execute(
                            sql.SQL(
                                "SELECT count(*), encode(sha256(convert_to(coalesce(string_agg(row_to_json(t)::text, E'\\n' ORDER BY row_to_json(t)::text), ''), 'UTF8')), 'hex') FROM {} t"
                            ).format(sql.Identifier(table))
                        ).fetchone()
                        for table in tables
                    }

                expected = fingerprints(snapshot)
                path = tmp_path / "recovery.dump"
                create_archive(
                    path,
                    ["docker", "exec", "-i", container],
                    database=owner.database,
                    user=owner.username,
                    snapshot=snapshot_id,
                )
            verify_archive(path)
            with path.open("rb") as archive:
                result = subprocess.run(
                    [
                        "docker",
                        "exec",
                        "-i",
                        container,
                        "pg_restore",
                        "--exit-on-error",
                        "--no-owner",
                        "-U",
                        owner.username,
                        "-d",
                        target,
                    ],
                    stdin=archive,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    timeout=300,
                )
            assert result.returncode == 0, "Restore failed (database credentials omitted)"
            target_dsn = owner.set(drivername="postgresql", database=target).render_as_string(
                hide_password=False
            )
            with psycopg.connect(target_dsn) as restored:
                restored.execute("SET TIME ZONE 'UTC'")
                actual = fingerprints(restored)
                assert actual == expected
                assert (
                    restored.execute("SELECT value FROM schema_metadata WHERE name='schema'").fetchone()[0]
                    == "2"
                )
                policies = restored.execute(
                    "SELECT c.relname,c.relrowsecurity,c.relforcerowsecurity FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'"
                ).fetchall()
                assert {name for name, enabled, forced in policies if enabled and forced} == scoped
                rows = restored.execute("SELECT * FROM reporting.governance LIMIT 1").fetchall()
                assert len(rows) == 1
            app_dsn = (
                make_url(app_source)
                .set(drivername="postgresql", database=target)
                .render_as_string(hide_password=False)
            )
            with psycopg.connect(app_dsn) as reader:
                # No scope set: restored row policies must hide all facts from the runtime login.
                for table in scoped:
                    assert (
                        reader.execute(
                            sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))
                        ).fetchone()[0]
                        == 0
                    )
            output = os.getenv("TEST_RECOVERY_OUTPUT")
            if output:
                evidence = Path(output)
                evidence.parent.mkdir(parents=True, exist_ok=True)
                evidence.write_text(
                    json.dumps(
                        {
                            "status": "passed",
                            "environment": "isolated CI PostgreSQL; synthetic test records only",
                            "snapshot_content_match": True,
                            "tables": len(tables),
                            "restored_rows": sum(item[0] for item in expected.values()),
                            "forced_rls_tables": len(scoped),
                            "unscoped_runtime_rows": 0,
                            "archive_bytes": path.stat().st_size,
                            "rehearsal_seconds": time.perf_counter() - started,
                        },
                        indent=2,
                    )
                    + "\n"
                )
        finally:
            if created:
                admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(target)))
