from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.endpoints import treks, auth, admin, bookings, wishlist, reviews, planned_treks, chat
from app.core.config import settings
from app.core.cache import init_redis, close_redis
from starlette.middleware.sessions import SessionMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    await init_redis()
    yield
    # shutdown
    await close_redis()


app = FastAPI(title="Trek Platform API", lifespan=lifespan)

allowed_origins = [
    settings.frontend_url.rstrip("/"),
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key)

app.include_router(treks.router, prefix="/api/v1/treks", tags=["treks"])
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])
app.include_router(bookings.router, prefix="/api/v1/bookings", tags=["bookings"])
app.include_router(wishlist.router, prefix="/api/v1/wishlist", tags=["wishlist"])
app.include_router(reviews.router, prefix="/api/v1/reviews", tags=["reviews"])
app.include_router(planned_treks.router, prefix="/api/v1/planned-treks", tags=["planned-treks"])
app.include_router(chat.router, prefix="/api/v1/chat", tags=["chat"])


@app.get("/health")
async def health():
    return {"status": "ok"}

# from contextlib import asynccontextmanager
# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware
# from fastapi_limiter import FastAPILimiter
# from app.api.v1.endpoints import treks, auth, admin, bookings, wishlist, reviews, planned_treks, chat
# from app.core.config import settings
# from app.core.cache import init_redis, close_redis
# from starlette.middleware.sessions import SessionMiddleware
# import redis.asyncio as aioredis


# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     # startup
#     await init_redis()
#     redis_client = aioredis.from_url(
#         settings.redis_url,
#         decode_responses=True,
#     )
#     await FastAPILimiter.init(redis_client)
#     yield
#     # shutdown
#     await close_redis()


# app = FastAPI(title="Trek Platform API", lifespan=lifespan)

# allowed_origins = [
#     settings.frontend_url.rstrip("/"),
#     "http://localhost:3000",
#     "http://127.0.0.1:3000",
# ]

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=allowed_origins,
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )
# app.add_middleware(SessionMiddleware, secret_key=settings.secret_key)

# app.include_router(treks.router, prefix="/api/v1/treks", tags=["treks"])
# app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
# app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])
# app.include_router(bookings.router, prefix="/api/v1/bookings", tags=["bookings"])
# app.include_router(wishlist.router, prefix="/api/v1/wishlist", tags=["wishlist"])
# app.include_router(reviews.router, prefix="/api/v1/reviews", tags=["reviews"])
# app.include_router(planned_treks.router, prefix="/api/v1/planned-treks", tags=["planned-treks"])
# app.include_router(chat.router, prefix="/api/v1/chat", tags=["chat"])


# @app.get("/health")
# async def health():
#     return {"status": "ok"}