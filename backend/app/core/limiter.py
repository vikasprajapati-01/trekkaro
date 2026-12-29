import logging
import secrets
from ipaddress import ip_address

from fastapi import HTTPException, Request, Response
from redis.exceptions import RedisError

from app.core import cache
from app.core.config import settings

logger = logging.getLogger(__name__)

# The first increment and expiration must succeed together. Repair any legacy
# counter that was left without a TTL if the old process stopped between calls.
WINDOW = """
local count = redis.call('INCR', KEYS[1])
local ttl = redis.call('TTL', KEYS[1])
if count == 1 or ttl < 0 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
    ttl = tonumber(ARGV[1])
end
return {count, ttl}
"""


def client_address(request: Request) -> str:
    key = settings.proxy_shared_secret
    peer = request.client.host if request.client else "unknown"
    if not key:
        return peer
    provided = request.headers.get("x-trek-proxy-key", "")
    if secrets.compare_digest(provided.encode(), key.encode()):
        try:
            return str(ip_address(request.headers.get("x-trek-client-ip", "")))
        except ValueError:
            pass
    return peer


class RateLimiter:
    """Fixed window per client, shared across backend instances."""

    def __init__(self, name: str, times: int, seconds: int = 60):
        self.name = name
        self.times = times
        self.seconds = seconds

    async def __call__(self, request: Request, response: Response):
        redis = cache.get_redis()
        if redis is None:
            if self.name == "chat":
                raise HTTPException(503, "Question limit unavailable")
            logger.warning("Rate limit unavailable for %s", self.name)
            return

        key = f"ratelimit:{self.name}:{client_address(request)}"
        try:
            count, ttl = await redis.eval(WINDOW, 1, key, self.seconds)
        except RedisError:
            if self.name == "chat":
                raise HTTPException(503, "Question limit unavailable") from None
            logger.warning("Redis unavailable, bypassing %s rate limit", self.name)
            return
        if count > self.times:
            raise HTTPException(
                429, "Too many requests. Please try again later.",
                headers={"Retry-After": str(max(1, ttl))},
            )


LoginRateLimit = RateLimiter("login", settings.login_per_minute)
RegisterRateLimit = RateLimiter("register", settings.register_per_minute)
VerifyRateLimit = RateLimiter("verify", settings.verify_per_minute)
ResendRateLimit = RateLimiter("resend", settings.resend_per_minute)
RecoveryRateLimit = RateLimiter("recovery", settings.recovery_per_minute)
ChatRateLimit = RateLimiter("chat", settings.chat_per_minute)
