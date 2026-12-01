from fastapi import Request
from fastapi_limiter.depends import RateLimiter

# 5 requests per 60 seconds per IP — for login
LoginRateLimit = RateLimiter(times=5, seconds=60)

# 3 requests per 60 seconds per IP — for register
RegisterRateLimit = RateLimiter(times=3, seconds=60)