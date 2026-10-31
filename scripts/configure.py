"""Generate private development secrets locally. No credential is printed."""

import os
import secrets
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    private = root / ".private"
    private.mkdir(mode=0o700, exist_ok=True)
    os.chmod(private, 0o700)
    if (root / ".env").exists() or any(private.glob("*_dsn")):
        raise SystemExit("Configuration exists. Existing credentials were preserved.")
    owner, app, redis, pepper = [secrets.token_urlsafe(40) for _ in range(4)]
    values = {
        "postgres_password": owner,
        "app_password": app,
        "redis_password": redis,
        "key_pepper": pepper,
        "app_dsn": f"postgresql+psycopg://start_app:{app}@db:5432/start",
        "admin_dsn": f"postgresql+psycopg://start_owner:{owner}@db:5432/start",
        "redis_dsn": f"redis://:{redis}@redis:6379/0",
        "app_local_dsn": f"postgresql+psycopg://start_app:{app}@localhost:5432/start",
        "admin_local_dsn": f"postgresql+psycopg://start_owner:{owner}@localhost:5432/start",
        "redis_local_dsn": f"redis://:{redis}@localhost:6379/0",
    }
    for name, value in values.items():
        fd = os.open(private / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(value + "\n")
        # The private parent blocks host access; bound secret files must be readable by the non-root container.
        os.chmod(private / name, 0o444)
    env = 'START_ENV=development\nSTART_ENABLE_DOCS=true\nSTART_ALLOWED_HOSTS=["localhost","127.0.0.1","testserver"]\nSTART_DATABASE_URL_FILE=.private/app_local_dsn\nSTART_MIGRATION_DATABASE_URL_FILE=.private/admin_local_dsn\nSTART_REDIS_URL_FILE=.private/redis_local_dsn\nSTART_KEY_PEPPER_FILE=.private/key_pepper\n'
    (root / ".env").write_text(env)
    os.chmod(root / ".env", 0o600)
    print("Local configuration created. Next: docker compose up -d db redis")


if __name__ == "__main__":
    main()
