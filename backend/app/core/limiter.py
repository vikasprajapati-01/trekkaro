from fastapi import HTTPException, Request, Response
from app.core import cache


class RateLimiter:
    """Fixed-window rate limit per client IP, stored in Redis.

    Replaces fastapi-limiter, which crashes on newer FastAPI versions
    ('_IncludedRouter' object has no attribute 'path').
    """

    def __init__(self, name: str, times: int, seconds: int):
        self.name = name
        self.times = times
        self.seconds = seconds

    async def __call__(self, request: Request, response: Response):
        redis = cache._redis
        if redis is None:
            return  # Redis not ready: fail open

        ip = request.client.host if request.client else "unknown"
        key = f"ratelimit:{self.name}:{ip}"

        try:
            count = await redis.incr(key)
            if count == 1:
                await redis.expire(key, self.seconds)
            if count > self.times:
                ttl = await redis.ttl(key)
                retry_after = str(ttl if ttl and ttl > 0 else self.seconds)
                raise HTTPException(
                    status_code=429,
                    detail="Too many requests. Please try again later.",
                    headers={"Retry-After": retry_after},
                )
        except HTTPException:
            raise
        except Exception:
            return  # Redis error: fail open instead of breaking login


# 5 requests per 60 seconds per IP — for login
LoginRateLimit = RateLimiter(name="login", times=5, seconds=60)

# 3 requests per 60 seconds per IP — for register
RegisterRateLimit = RateLimiter(name="register", times=3, seconds=60)