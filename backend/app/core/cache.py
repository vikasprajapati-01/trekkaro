import json
from app.core.observability import event
import logging
from redis.exceptions import RedisError
import redis.asyncio as aioredis
from app.core.config import settings

logger = logging.getLogger(__name__)
_redis: aioredis.Redis | None = None


async def init_redis():
    global _redis
    _redis = aioredis.from_url(
        settings.redis_url,
        decode_responses=True, socket_connect_timeout=2, socket_timeout=2,
    )


async def close_redis():
    global _redis
    if _redis:
        redis, _redis = _redis, None
        await redis.aclose()


def get_redis() -> aioredis.Redis | None:
    return _redis


async def cache_get(key: str):
    if not _redis:
        return None
    try:
        val = await _redis.get(key)
        event("metadata_cache", result="hit" if val else "miss")
        return json.loads(val) if val else None
    except (RedisError, ValueError):
        logger.warning("Metadata cache read failed")
        return None


async def cache_set(key: str, value, ttl_seconds: int):
    if _redis:
        try:
            await _redis.set(key, json.dumps(value), ex=ttl_seconds)
        except RedisError:
            logger.warning("Metadata cache write failed")


async def cache_delete(key: str):
    if _redis:
        try:
            await _redis.delete(key)
        except RedisError:
            logger.warning("Metadata cache invalidation failed")
