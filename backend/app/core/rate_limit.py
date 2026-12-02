"""Simple in-memory token-bucket rate limiter.

Process-local: good enough for a single API instance and for tests. A
Redis-backed limiter is required for multi-instance deployments (see ISSUES).
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import RateLimited


@dataclass
class _Bucket:
    tokens: float
    updated: float


class TokenBucketLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._buckets: dict[tuple[str, str], _Bucket] = {}
        self._lock = threading.Lock()
        self._clock = clock

    def hit(self, scope: str, key: str, per_minute: int) -> float | None:
        """Consume one token. Returns None if allowed, otherwise seconds to wait."""
        capacity = float(per_minute)
        rate = capacity / 60.0
        now = self._clock()
        with self._lock:
            bucket = self._buckets.get((scope, key))
            if bucket is None:
                bucket = _Bucket(tokens=capacity, updated=now)
                self._buckets[(scope, key)] = bucket
            bucket.tokens = min(capacity, bucket.tokens + (now - bucket.updated) * rate)
            bucket.updated = now
            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
                return None
            return (1.0 - bucket.tokens) / rate

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


limiter = TokenBucketLimiter()


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def rate_limit(scope: str) -> Callable[[Request], None]:
    def dependency(request: Request) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return
        per_minute = {
            "auth": settings.rate_limit_auth_per_minute,
            "assistant": settings.rate_limit_assistant_per_minute,
        }.get(scope, 60)
        wait = limiter.hit(scope, _client_key(request), per_minute)
        if wait is not None:
            retry = max(1, math.ceil(wait))
            raise RateLimited(details={"retry_after_seconds": retry}, headers={"Retry-After": str(retry)})

    return dependency
