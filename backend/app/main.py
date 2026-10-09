from fastapi import FastAPI
from app.api.v1.endpoints import treks, auth, admin
from app.core.config import settings
from starlette.middleware.sessions import SessionMiddleware

app = FastAPI(title="Trek Platform API")

app.add_middleware(SessionMiddleware, secret_key=settings.secret_key)
app.include_router(treks.router, prefix="/api/v1/treks", tags=["treks"])
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])

@app.get("/health")
async def health():
    return {"status": "ok"}