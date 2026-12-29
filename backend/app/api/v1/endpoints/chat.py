import logging
import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import get_db
from app.core.limiter import ChatRateLimit
from app.models.user import User
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.api.v1.endpoints.auth import get_current_user
from app.api.v1.endpoints.treks import bookable_batches
from app.ml.rag import facts
from app.ml.rag.retriever import retrieve
from app.ml.rag.generator import generate_answer

router = APIRouter()
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=400)
    trek_id: UUID | None = None
    compare_with: str | None = Field(default=None, min_length=1, max_length=150)


class Source(BaseModel):
    id: UUID
    name: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source] = Field(default_factory=list)
    status: str = "answered"


def abstain(message="I don’t have enough catalogue information to answer that."):
    return ChatResponse(answer=message, status="insufficient")


def answered(answer, treks):
    return ChatResponse(answer=answer, sources=[Source(id=t.id, name=t.name) for t in treks])


async def structured(db, question, selected, fields):
    filters = []
    for operator, value, unit in facts.LIMIT.findall(question):
        column = Trek.duration_days if unit.startswith("day") else TrekBatch.price
        number = int(value)
        if number > 10000000:
            return abstain()
        filters.append(column <= number if operator in ("up to", "at most") else column < number)
    for level in ("easy", "moderate", "hard", "extreme"):
        if re.search(rf"\b{level}\b", question) and not selected:
            filters.append(func.lower(Trek.difficulty) == level)
    if not selected and not filters:
        return abstain("Choose a trek first or specify a duration or price limit.")
    batches = []
    if filters or "inventory" in fields:
        # Limit each trek independently so a busy schedule cannot hide the other trek.
        ranked = select(
            TrekBatch.id.label("batch_id"),
            func.row_number().over(partition_by=Trek.id, order_by=(TrekBatch.start_date, TrekBatch.id))
            .label("position"),
        ).select_from(Trek).join(TrekBatch, bookable_batches()).where(*filters)
        if selected:
            ranked = ranked.where(Trek.id.in_([t.id for t in selected]))
        ranked = ranked.subquery()
        query = (select(Trek, TrekBatch).join(TrekBatch, TrekBatch.trek_id == Trek.id)
                 .join(ranked, ranked.c.batch_id == TrekBatch.id).where(ranked.c.position <= 3))
        rows = await db.execute(query.order_by(TrekBatch.start_date, TrekBatch.id).limit(9))
        matches = {}
        for trek, batch in rows:
            matches[trek.id] = trek
            batches.append(batch)
        if not selected:
            selected = list(matches.values())[:3]
        elif filters:
            selected = [t for t in selected if t.id in matches]
        if not selected:
            return abstain("No matching open departures found.")
    lines = [(t, facts.summary(t, fields, batches)) for t in selected]
    if any(not line for _, line in lines):
        return abstain()
    answer = "\n".join(line for _, line in lines)
    if "inventory" in fields and batches:
        answer += "\nShowing up to three upcoming departures per trek."
    return answered(answer, selected)


@router.post("/", response_model=ChatResponse, dependencies=[Depends(ChatRateLimit)])
async def chat(body: ChatRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    question = body.question.casefold().replace(",", "")
    selected = []
    if body.trek_id:
        current = await db.get(Trek, body.trek_id)
        if not current:
            raise HTTPException(404, "Trek not found")
        selected.append(current)
    if facts.UNSUPPORTED.search(question):
        return abstain()
    if body.compare_with or facts.COMPARE.search(facts.LIMIT.sub("", question)):
        if not selected or not body.compare_with:
            return abstain("Use the comparison field to specify the second trek.")
        other = list(await db.scalars(select(Trek).where(
            func.lower(Trek.name) == body.compare_with.lower(), Trek.id != body.trek_id
        ).limit(2)))
        if len(other) != 1:
            return abstain("Enter a unique, different catalogue trek name.")
        selected.extend(other)
    fields = facts.requested(question)
    if len(selected) > 1 and not fields:
        fields = ["region", "duration", "difficulty", "altitude", "season"]
    if fields or facts.LIMIT.search(question):
        return await structured(db, question, selected, fields or ["inventory"])
    if not re.search(r"\b(tell me|describe|description|landscape|scenery|forest|valley|lake|meadow|trail|overview)\b", question):
        return abstain()
    try:
        records = selected or await retrieve(body.question, db)
        if not records:
            return abstain()
        source = await generate_answer(records, body.question)
    except SQLAlchemyError:
        raise
    except Exception as error:
        logger.warning("ai_unavailable category=%s", type(error).__name__)
        raise HTTPException(503, "Trek assistant unavailable. Try again later.") from None
    if not source or not source.description.strip():
        return abstain()
    return answered(f"{source.name} — catalogue description\n{source.description[:1500]}", [source])
