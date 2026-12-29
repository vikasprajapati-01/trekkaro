from contextlib import asynccontextmanager
import asyncio
from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.cache import get_redis
from app.core.observability import RequestLog
from app.db.session import get_db
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.endpoints import treks, auth, admin, bookings, wishlist, reviews, planned_treks, chat
from app.core.config import settings
from app.api.v1.endpoints import google_auth, payment_events
from app.core.cache import init_redis, close_redis
from starlette.middleware.sessions import SessionMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_redis()
    try:
        yield
    finally:
        await close_redis()


app = FastAPI(title="Trekkaro API", lifespan=lifespan)
app.add_middleware(RequestLog)

allowed_origins = [settings.frontend_url]
if settings.app_env == "development":
    allowed_origins.extend(["http://localhost:3000", "http://127.0.0.1:3000"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(
    SessionMiddleware, secret_key=settings.secret_key, max_age=600,
    https_only=settings.app_env == "production" or settings.google_redirect_uri.startswith("https://"),
    session_cookie="trekkaro_oauth",
)

app.include_router(treks.router, prefix="/api/v1/treks", tags=["treks"])
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(google_auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])
app.include_router(bookings.router, prefix="/api/v1/bookings", tags=["bookings"])
app.include_router(payment_events.router, prefix="/api/v1/webhooks", tags=["webhooks"])
app.include_router(wishlist.router, prefix="/api/v1/wishlist", tags=["wishlist"])
app.include_router(reviews.router, prefix="/api/v1/reviews", tags=["reviews"])
app.include_router(planned_treks.router, prefix="/api/v1/planned-treks", tags=["planned-treks"])
app.include_router(chat.router, prefix="/api/v1/chat", tags=["chat"])


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # FastAPI's default response includes submitted input, including credentials.
    fields = [{"loc": e["loc"], "type": e["type"], "msg": e["msg"]} for e in exc.errors()]
    return JSONResponse({"detail": fields}, status_code=422)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/ready")
async def readiness(response: Response, db: AsyncSession = Depends(get_db)):
    try:
        database = await asyncio.wait_for(db.scalar(text("SELECT 1")), timeout=3) == 1
    except Exception:
        database = False
    try:
        redis = get_redis()
        cache = redis is not None and await asyncio.wait_for(redis.ping(), timeout=2)
    except Exception:
        cache = False
    if not database:
        response.status_code = 503
    return {
        "database": "ok" if database else "unavailable",
        "cache": "ok" if cache else "degraded",
        "providers": "not_probed",
    }
