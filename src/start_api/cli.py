import argparse
import os
import re
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session

from .config import settings
from .database import make_engine
from .models import APIKey, ReportingPrincipal, Tenant
from .security import SCOPES, key_hash, new_key


def private_write(path, data):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as f:
        f.write(data)
    return path


def create_key(s, config, tenant_id, mode, producer, scopes, days, output):
    if not s.get(Tenant, tenant_id):
        raise ValueError("Unknown tenant")
    if not scopes or not scopes <= SCOPES:
        raise ValueError("Unknown or empty scopes")
    if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,64}", producer):
        raise ValueError("Invalid producer identifier")
    if not 1 <= days <= 365:
        raise ValueError("Key lifetime must be 1..365 days")
    token, key_id = new_key(mode), secrets.token_hex(12)
    key = APIKey(
        id=key_id,
        tenant_id=tenant_id,
        key_hash=key_hash(token, config.key_pepper.get_secret_value()),
        producer=producer,
        data_mode=mode,
        scopes=sorted(scopes),
        expires_at=datetime.now(UTC) + timedelta(days=days),
    )
    s.add(key)
    s.flush()
    private_write(
        output,
        f"START_API_URL=http://localhost:8000\nSTART_API_KEY={token}\nSTART_TENANT_ID={tenant_id}\nSTART_KEY_ID={key_id}\nSTART_DATA_MODE={mode}\n",
    )
    s.commit()
    print(f"Created {mode} credential {key_id}; credentials written to {output}")


def main():
    parser = argparse.ArgumentParser(description="Local administrator commands; use the migration identity")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("migrate")
    init = sub.add_parser("init")
    init.add_argument("--name", required=True)
    init.add_argument("--mode", choices=["live", "demo"], required=True)
    init.add_argument("--out", required=True)
    keys = sub.add_parser("key-create")
    keys.add_argument("--tenant", required=True)
    keys.add_argument("--mode", choices=["live", "demo"], required=True)
    keys.add_argument("--producer", required=True)
    keys.add_argument("--scopes", required=True, help="Comma-separated ingest,read,prices,finance,observe")
    keys.add_argument("--days", type=int, default=90)
    keys.add_argument("--out", required=True)
    revoke = sub.add_parser("key-revoke")
    revoke.add_argument("key_id")
    reporter = sub.add_parser("reporter-create")
    reporter.add_argument("--tenant", required=True)
    reporter.add_argument("--mode", choices=["live", "demo"], required=True)
    reporter.add_argument("--role", required=True, help="start_bi_<letters_digits_underscores>")
    reporter.add_argument("--out", required=True)
    args = parser.parse_args()
    config = settings()
    if args.command == "migrate":
        command.upgrade(Config("alembic.ini"), "head")
        print("Schema is current")
        return
    url = (config.migration_database_url or config.database_url).get_secret_value()
    engine = make_engine(url)
    with Session(engine) as s:
        if args.command == "init":
            if not 1 <= len(args.name) <= 100:
                raise ValueError("Tenant name must be 1..100 characters")
            tenant = Tenant(id=str(uuid4()), name=args.name)
            s.add(tenant)
            s.flush()
            create_key(s, config, tenant.id, args.mode, "bootstrap", SCOPES, 30, args.out)
            print("Tenant:", tenant.id)
        elif args.command == "key-create":
            create_key(
                s,
                config,
                args.tenant,
                args.mode,
                args.producer,
                set(args.scopes.split(",")),
                args.days,
                args.out,
            )
        elif args.command == "key-revoke":
            row = s.get(APIKey, args.key_id)
            if not row:
                raise ValueError("Unknown key")
            row.revoked_at = datetime.now(UTC)
            s.commit()
            print("Credential revoked:", args.key_id)
        elif args.command == "reporter-create":
            if engine.dialect.name != "postgresql":
                raise ValueError("Power BI reporter provisioning requires PostgreSQL")
            if not re.fullmatch(r"start_bi_[a-z0-9_]{1,40}", args.role):
                raise ValueError("Invalid reporting role name")
            if not s.get(Tenant, args.tenant):
                raise ValueError("Unknown tenant")
            if s.get(ReportingPrincipal, args.role):
                raise ValueError("Reporting principal already exists")
            from psycopg import sql

            password = secrets.token_urlsafe(32)
            with s.connection().connection.driver_connection.cursor() as cur:
                cur.execute(
                    sql.SQL(
                        "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE CONNECTION LIMIT 20"
                    ).format(sql.Identifier(args.role), sql.Literal(password))
                )
                cur.execute(sql.SQL("GRANT start_reporter TO {}").format(sql.Identifier(args.role)))
                cur.execute(
                    sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(
                        sql.Identifier(args.role)
                    )
                )
                cur.execute(
                    sql.SQL("ALTER ROLE {} SET statement_timeout = '30s'").format(sql.Identifier(args.role))
                )
                cur.execute(sql.SQL("ALTER ROLE {} SET timezone = 'UTC'").format(sql.Identifier(args.role)))
            s.add(ReportingPrincipal(role_name=args.role, tenant_id=args.tenant, data_mode=args.mode))
            private_write(
                args.out,
                f"POWERBI_SERVER=localhost:5432\nPOWERBI_DATABASE=start\nPOWERBI_USERNAME={args.role}\nPOWERBI_PASSWORD={password}\nSTART_TENANT_ID={args.tenant}\nSTART_DATA_MODE={args.mode}\n",
            )
            s.commit()
            print("Read-only Power BI credential written to", args.out)
    engine.dispose()


if __name__ == "__main__":
    main()
