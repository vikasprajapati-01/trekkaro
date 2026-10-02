from fastapi import FastAPI
from app.api.v1.endpoints import treks, auth

app = FastAPI(title="Trek Platform API")

app.include_router(treks.router, prefix="/api/v1/treks", tags=["treks"])
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])

@app.get("/health")
async def health():
    return {"status": "ok"}