import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Lock

from fastapi import HTTPException
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings
from .database import scope_session
from .models import APIKey

SCOPES = {"ingest", "read", "prices", "finance", "observe"}


def key_hash(token: str, pepper: str):
    return hmac.new(pepper.encode(), token.encode(), hashlib.sha256).hexdigest()


def new_key(mode: str):
    return "start_" + mode + "_" + secrets.token_urlsafe(32)


def aware(value):
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


@dataclass(frozen=True)
class Principal:
    key_id: str
    tenant_id: str
    data_mode: str
    producer: str
    scopes: frozenset[str]


class RateLimiter:
    SCRIPT = (
        "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]) end; return n"
    )

    def __init__(self, settings: Settings):
        self.settings = settings
        self.redis = (
            Redis.from_url(settings.redis_url.get_secret_value(), socket_timeout=2, socket_connect_timeout=2)
            if settings.redis_url
            else None
        )
        self._memory = {}
        self._streams = {}
        self._lock = Lock()

    def check(self, key_id: str):
        window = int(time.time()) // 60
        if self.redis:
            try:
                n = self.redis.eval(self.SCRIPT, 1, f"start:rate:{key_id}:{window}", 65)
            except RedisError:
                raise HTTPException(503, "Rate limiter unavailable", headers={"Retry-After": "5"}) from None
        elif self.settings.env == "production":
            raise HTTPException(503, "Rate limiter unavailable")
        else:
            with self._lock:
                self._memory = {k: v for k, v in self._memory.items() if k[1] == window}
                index = (key_id, window)
                n = self._memory[index] = self._memory.get(index, 0) + 1
        if n > self.settings.rate_limit_per_minute:
            raise HTTPException(
                429, "Rate limit exceeded", headers={"Retry-After": str(60 - int(time.time()) % 60)}
            )

    def stream_lease(self, key_id: str):
        lease, now = secrets.token_hex(16), time.time()
        key = "start:streams:" + key_id
        if self.redis:
            script = "redis.call('ZREMRANGEBYSCORE',KEYS[1],'-inf',ARGV[1]); if redis.call('ZCARD',KEYS[1])>=3 then return 0 end; redis.call('ZADD',KEYS[1],ARGV[2],ARGV[3]); redis.call('EXPIRE',KEYS[1],95); return 1"
            try:
                allowed = self.redis.eval(script, 1, key, now, now + 90, lease)
            except RedisError:
                raise HTTPException(503, "Stream limiter unavailable") from None
        else:
            with self._lock:
                streams = self._streams.setdefault(key_id, {})
                for old in [k for k, expiry in streams.items() if expiry < now]:
                    del streams[old]
                allowed = len(streams) < 3
                if allowed:
                    streams[lease] = now + 90
        if not allowed:
            raise HTTPException(429, "At most three streams per credential", headers={"Retry-After": "60"})

        def release():
            if self.redis:
                try:
                    self.redis.zrem(key, lease)
                except RedisError:
                    pass  # A crashed or disconnected lease expires automatically.
            else:
                with self._lock:
                    self._streams.get(key_id, {}).pop(lease, None)

        return release


def authenticate(session: Session, token: str, config: Settings, limiter: RateLimiter) -> Principal:
    if not 40 <= len(token) <= 160:
        raise HTTPException(401, "Invalid credential", headers={"WWW-Authenticate": "Bearer"})
    row = session.scalar(
        select(APIKey).where(APIKey.key_hash == key_hash(token, config.key_pepper.get_secret_value()))
    )
    if not row or row.revoked_at is not None or aware(row.expires_at) <= datetime.now(UTC):
        raise HTTPException(401, "Invalid or expired credential", headers={"WWW-Authenticate": "Bearer"})
    limiter.check(row.id)
    scope_session(session, row.tenant_id, row.data_mode)
    return Principal(row.id, row.tenant_id, row.data_mode, row.producer, frozenset(row.scopes))
