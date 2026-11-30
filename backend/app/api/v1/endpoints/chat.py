from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User
from app.api.v1.endpoints.auth import get_current_user
from app.ml.rag.retriever import retrieve
from app.ml.rag.generator import generate_answer

router = APIRouter()


class ChatRequest(BaseModel):
    question: str


class ChatResponse(BaseModel):
    answer: str


@router.post("/", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    RAG chat endpoint.
    1. Retrieve top-3 relevant treks via pgvector similarity search.
    2. Build a grounded prompt from those treks.
    3. Call Gemini Flash to generate the answer.
    """
    treks = await retrieve(body.question, db)
    answer = await generate_answer(treks, body.question)
    return ChatResponse(answer=answer)