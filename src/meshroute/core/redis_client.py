import json
from typing import Any

import redis.asyncio as aioredis
from redis.asyncio import Redis

from meshroute.core.config import get_settings

_pool: Redis | None = None


async def get_redis() -> Redis:
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )
    return _pool


async def close_redis() -> None:
    global _pool
    if _pool is not None:
        await _pool.aclose()
        _pool = None


class RedisStateStore:
    """Thin wrapper around Redis for agent state management."""

    def __init__(self, client: Redis, namespace: str) -> None:
        self._r = client
        self._ns = namespace

    def _key(self, entity_id: str) -> str:
        return f"{self._ns}:{entity_id}"

    async def set(self, entity_id: str, data: dict[str, Any], ttl: int = 3600) -> None:
        await self._r.setex(self._key(entity_id), ttl, json.dumps(data))

    async def get(self, entity_id: str) -> dict[str, Any] | None:
        raw = await self._r.get(self._key(entity_id))
        return json.loads(raw) if raw else None

    async def delete(self, entity_id: str) -> None:
        await self._r.delete(self._key(entity_id))

    async def update(self, entity_id: str, partial: dict[str, Any], ttl: int = 3600) -> None:
        existing = await self.get(entity_id) or {}
        existing.update(partial)
        await self.set(entity_id, existing, ttl)

    async def incr_float(self, entity_id: str, field: str, amount: float) -> float:
        key = f"{self._key(entity_id)}:{field}"
        return float(await self._r.incrbyfloat(key, amount))
