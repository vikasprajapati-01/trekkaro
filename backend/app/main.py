from fastapi import FastAPI
from app.api.v1.endpoints import treks

app = FastAPI(title="Trek Platform API")

app.include_router(treks.router, prefix="/api/v1/treks", tags=["treks"])

@app.get("/health")
async def health():
    return {"status": "ok"}