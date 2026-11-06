import importlib.util
from pathlib import Path

import pytest
from pydantic import ValidationError

from start_api.config import Settings, settings


def test_production_requires_postgres_redis_and_explicit_hosts():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, env="production", database_url="sqlite:///local.db", key_pepper="x" * 32)
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            env="production",
            database_url="postgresql+psycopg://x@localhost/start",
            redis_url="redis://localhost",
            key_pepper="x" * 32,
            allowed_hosts=["*"],
        )


def test_mounted_secret_loading(tmp_path, monkeypatch):
    monkeypatch.delenv("START_KEY_PEPPER", raising=False)
    p = tmp_path / "pepper"
    p.write_text("private-test-value" * 3)
    c = Settings(_env_file=None, database_url="sqlite:///local.db", key_pepper_file=p)
    assert c.key_pepper.get_secret_value() == p.read_text()


def test_explicit_environment_secret_takes_precedence_over_file(tmp_path, monkeypatch):
    p = tmp_path / "pepper"
    p.write_text("file-secret-value" * 3)
    supplied = "environment-secret-value" * 3
    monkeypatch.setenv("START_KEY_PEPPER", supplied)
    c = Settings(_env_file=None, env="testing", database_url="sqlite:///local.db", key_pepper_file=p)
    assert c.key_pepper.get_secret_value() == supplied


def test_isolated_runs_can_disable_local_dotenv(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("START_REDIS_URL_FILE=does-not-exist\n")
    monkeypatch.setenv("START_ENV_FILE", "")
    monkeypatch.setenv("START_DATABASE_URL", "sqlite:///local.db")
    monkeypatch.setenv("START_KEY_PEPPER", "test-only-pepper" * 4)
    settings.cache_clear()
    try:
        assert settings().redis_url is None
    finally:
        settings.cache_clear()


def test_powerbi_schemas_and_bindings():
    path = Path(__file__).resolve().parents[1] / "scripts/validate_powerbi.py"
    spec = importlib.util.spec_from_file_location("validate_powerbi", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.validate() > 50
