from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from redis.exceptions import ConnectionError

from start_api.config import Settings
from start_api.security import RateLimiter


def test_rate_limit_and_stream_connection_bound():
    c = Settings(
        _env_file=None, database_url="sqlite:///local.db", key_pepper="x" * 32, rate_limit_per_minute=1
    )
    limiter = RateLimiter(c)
    limiter.check("key")
    with pytest.raises(HTTPException) as exc:
        limiter.check("key")
    assert exc.value.status_code == 429
    leases = [limiter.stream_lease("key") for _ in range(3)]
    with pytest.raises(HTTPException):
        limiter.stream_lease("key")
    leases[0]()
    limiter.stream_lease("key")()
    for release in leases:
        release()


def test_redis_failure_rejects_authenticated_work():
    c = Settings(_env_file=None, database_url="sqlite:///local.db", key_pepper="x" * 32)
    limiter = RateLimiter(c)
    limiter.redis = Mock()
    limiter.redis.eval.side_effect = ConnectionError("unavailable")
    with pytest.raises(HTTPException) as exc:
        limiter.check("key")
    assert exc.value.status_code == 503
