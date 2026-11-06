from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from start_api.config import settings
from start_api.models import Base


def test_upgrade_preserves_existing_schema_and_downgrade_removes_only_governance(tmp_path, monkeypatch):
    url = "sqlite:///" + str(tmp_path / "migrate.sqlite")
    monkeypatch.setenv("START_ENV_FILE", "")
    monkeypatch.setenv("START_ENV", "testing")
    monkeypatch.setenv("START_DATABASE_URL", url)
    monkeypatch.setenv("START_MIGRATION_DATABASE_URL", url)
    monkeypatch.setenv("START_KEY_PEPPER", "migration-test-pepper" * 3)
    settings.cache_clear()
    engine = create_engine(url)
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "0001")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO tenants(id,name,created_at) VALUES ('existing','Preserve me',CURRENT_TIMESTAMP)"
                )
            )
        command.upgrade(config, "head")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT value FROM schema_metadata WHERE name='schema'")) == "2"
            assert connection.scalar(text("SELECT name FROM tenants WHERE id='existing'")) == "Preserve me"
            changes = compare_metadata(MigrationContext.configure(connection), Base.metadata)
            assert changes == []
        command.downgrade(config, "0001")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT value FROM schema_metadata WHERE name='schema'")) == "1"
            assert connection.scalar(text("SELECT name FROM tenants WHERE id='existing'")) == "Preserve me"
            assert "governance_observations" not in inspect(connection).get_table_names()
        command.upgrade(config, "head")
    finally:
        engine.dispose()
        settings.cache_clear()
