import json
import redis.asyncio as aioredis
from app.core.config import settings

_redis: aioredis.Redis | None = None


async def init_redis():
    global _redis
    _redis = aioredis.from_url(
        settings.redis_url,
        decode_responses=True,
    )


async def close_redis():
    if _redis:
        await _redis.aclose()


def get_redis() -> aioredis.Redis | None:
    return _redis


async def cache_get(key: str):
    if not _redis:
        return None
    val = await _redis.get(key)
    return json.loads(val) if val else None


async def cache_set(key: str, value, ttl_seconds: int):
    if not _redis:
        return
    await _redis.set(key, json.dumps(value), ex=ttl_seconds)


async def cache_delete(key: str):
    if not _redis:
        return
    await _redis.delete(key)


async def cache_delete_pattern(pattern: str):
    """Delete all keys matching a pattern e.g. 'trek:*'"""
    if not _redis:
        return
    keys = await _redis.keys(pattern)
    if keys:
        await _redis.delete(*keys)