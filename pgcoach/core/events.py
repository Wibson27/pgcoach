"""Redis pub/sub for live dashboard updates.

Channel layout is intentionally flat for v1:
    pgcoach:events    -> JSON-encoded event envelopes

Envelope shape:
    {
        "type": "observation" | "regression" | "recommendation",
        "database_id": int,
        "payload": {...}
    }
"""

import orjson
import redis.asyncio as aioredis

from pgcoach.core.config import Settings

EVENTS_CHANNEL = "pgcoach:events"


class EventBus:
    def __init__(self, settings: Settings) -> None:
        self._redis = aioredis.from_url(settings.redis_url, decode_responses=False)

    async def publish(self, event_type: str, payload: dict) -> None:
        envelope = {"type": event_type, "payload": payload}
        await self._redis.publish(EVENTS_CHANNEL, orjson.dumps(envelope))

    async def subscribe(self):
        """Yields decoded envelopes forever."""
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(EVENTS_CHANNEL)
        try:
            async for message in pubsub.listen():
                if message["type"] != "message":
                    continue
                yield orjson.loads(message["data"])
        finally:
            await pubsub.unsubscribe(EVENTS_CHANNEL)
            await pubsub.aclose()

    async def close(self) -> None:
        await self._redis.aclose()
