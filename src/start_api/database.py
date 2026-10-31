from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session


def make_engine(url: str):
    options = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False}
    else:
        options.update(pool_size=10, max_overflow=10, pool_timeout=10, pool_recycle=1800)
        options["connect_args"] = {
            "options": "-c statement_timeout=15000 -c lock_timeout=5000 -c timezone=UTC"
        }
    engine = create_engine(url, **options)
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def sqlite_pragmas(conn, _):
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA busy_timeout=5000")

    return engine


def scope_session(session: Session, tenant_id: str, data_mode: str):
    if session.bind.dialect.name == "postgresql":
        session.execute(
            text(
                "SELECT set_config('start.tenant_id', :tenant, true), set_config('start.data_mode', :mode, true)"
            ),
            {"tenant": tenant_id, "mode": data_mode},
        )
    session.info.update(tenant_id=tenant_id, data_mode=data_mode)


def tenant_lock(session: Session, tenant_id: str, data_mode: str):
    # Serializes commits for each tenant/mode so an outbox cursor never skips a late commit.
    if session.bind.dialect.name == "postgresql":
        session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:scope, 0))"),
            {"scope": tenant_id + ":" + data_mode},
        )
