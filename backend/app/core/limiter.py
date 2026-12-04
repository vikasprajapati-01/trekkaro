from fastapi import HTTPException, Request

from app.core.cache import get_redis


def _rate_limit(name: str, times: int, seconds: int):
    async def dependency(request: Request):
        redis = get_redis()
        if redis is None:
            return  # Redis not available: don't block requests

        ip = request.client.host if request.client else "unknown"
        key = f"ratelimit:{name}:{ip}"
        try:
            count = await redis.incr(key)
            if count == 1:
                await redis.expire(key, seconds)
            ttl = await redis.ttl(key) if count > times else 0
        except Exception:
            return  # Redis error: fail open

        if count > times:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please try again shortly.",
                headers={"Retry-After": str(max(ttl, 1))},
            )

    return dependency


# 5 requests per 60 seconds per IP: login
LoginRateLimit = _rate_limit("login", 5, 60)

# 3 requests per 60 seconds per IP: register
RegisterRateLimit = _rate_limit("register", 3, 60)