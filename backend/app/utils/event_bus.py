import asyncio
import json
import time
from typing import Any, AsyncIterator, Dict, Set

import redis.asyncio as aioredis
import structlog

from backend.app.config import settings

logger = structlog.get_logger(__name__)


class NotebookEventBus:
    def __init__(self):
        self._local_subscribers: Dict[str, Set[asyncio.Queue]] = {}
        self._redis_retry_after: float = 0.0

    def _channel(self, notebook_id: str) -> str:
        return f"notebook:{notebook_id}:events"

    async def publish(self, notebook_id: str, payload: Dict[str, Any]) -> None:
        encoded = json.dumps(payload)
        for queue in list(self._local_subscribers.get(notebook_id, set())):
            await queue.put(payload)

        if settings.ENVIRONMENT.lower() == "test" or time.monotonic() < self._redis_retry_after:
            return

        try:
            client = aioredis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=0.35)
            await client.publish(self._channel(notebook_id), encoded)
            await client.aclose()
        except Exception as exc:
            self._redis_retry_after = time.monotonic() + 30.0
            logger.debug("redis_pubsub_publish_skipped", error=str(exc))

    async def subscribe(self, notebook_id: str) -> AsyncIterator[Dict[str, Any]]:
        queue: asyncio.Queue = asyncio.Queue()
        self._local_subscribers.setdefault(notebook_id, set()).add(queue)
        pubsub = None
        client = None

        if settings.ENVIRONMENT.lower() != "test" and time.monotonic() >= self._redis_retry_after:
            try:
                client = aioredis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=0.35)
                await client.ping()
                pubsub = client.pubsub()
                await pubsub.subscribe(self._channel(notebook_id))
            except Exception:
                self._redis_retry_after = time.monotonic() + 30.0
                pubsub = None
                if client:
                    await client.aclose()
                    client = None

        try:
            while True:
                if pubsub is not None:
                    msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=0.25)
                    if msg and msg.get("data"):
                        yield json.loads(msg["data"])
                        continue
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=0.25)
                    yield item
                except asyncio.TimeoutError:
                    yield {"heartbeat": True}
        finally:
            self._local_subscribers.get(notebook_id, set()).discard(queue)
            if pubsub is not None:
                await pubsub.unsubscribe(self._channel(notebook_id))
                await pubsub.aclose()
            if client is not None:
                await client.aclose()


event_bus = NotebookEventBus()
