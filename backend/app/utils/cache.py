import asyncio
import json
import time
from typing import Any, Optional

import redis.asyncio as aioredis
import structlog

from backend.app.config import settings

logger = structlog.get_logger(__name__)


class AsyncCache:
    def __init__(self, redis_url: Optional[str] = None):
        self.redis_url = redis_url or settings.REDIS_URL
        self._client: Optional[aioredis.Redis] = None
        self._retry_after: float = 0.0
        self._lock = asyncio.Lock()
        self._memory_fallback: dict[str, tuple[float, str]] = {}

    async def _get_client(self) -> Optional[aioredis.Redis]:
        if settings.ENVIRONMENT.lower() == "test":
            return None
        if time.monotonic() < self._retry_after:
            return None
        async with self._lock:
            if time.monotonic() < self._retry_after:
                return None
            if self._client is None:
                try:
                    client = aioredis.from_url(
                        self.redis_url,
                        decode_responses=True,
                        socket_connect_timeout=0.3,
                        socket_timeout=0.5,
                    )
                    await client.ping()
                    self._client = client
                except Exception as exc:
                    logger.warning("redis_cache_unavailable", error=str(exc))
                    self._client = None
                    self._retry_after = time.monotonic() + 60.0
            return self._client

    async def get_json(self, key: str) -> Optional[Any]:
        client = await self._get_client()
        if client is not None:
            try:
                raw = await client.get(key)
                return json.loads(raw) if raw else None
            except Exception as exc:
                logger.warning("redis_get_failed", key=key, error=str(exc))
                self._client = None
                self._retry_after = time.monotonic() + 60.0

        entry = self._memory_fallback.get(key)
        if not entry:
            return None
        expires_at, raw = entry
        if time.monotonic() > expires_at:
            self._memory_fallback.pop(key, None)
            return None
        return json.loads(raw)

    async def set_json(self, key: str, value: Any, ttl_seconds: int = 86400) -> None:
        raw = json.dumps(value)
        client = await self._get_client()
        if client is not None:
            try:
                await client.set(key, raw, ex=ttl_seconds)
                return
            except Exception as exc:
                logger.warning("redis_set_failed", key=key, error=str(exc))
                self._client = None
                self._retry_after = time.monotonic() + 60.0

        self._memory_fallback[key] = (time.monotonic() + ttl_seconds, raw)


class AsyncIntervalLimiter:
    def __init__(self, min_interval_seconds: float):
        self.min_interval = min_interval_seconds
        self._lock = asyncio.Lock()
        self._last_call = 0.0

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            wait = self.min_interval - (now - self._last_call)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_call = time.monotonic()


cache_client = AsyncCache()
