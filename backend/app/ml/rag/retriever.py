"""Rank only current embeddings. Cosine distance does not require unit vectors."""
import asyncio
from app.core.observability import event
from time import perf_counter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.trek import Trek
from app.models.trek_embedding import TrekEmbedding
from app.ml.rag.embedder import embed_query, valid_vector



async def retrieve(query: str, db: AsyncSession, top_k=3, max_distance=0.35):
    start = perf_counter()
    try:
        vector = await asyncio.wait_for(asyncio.to_thread(embed_query, query), 10)
        if not valid_vector(vector):
            raise ValueError("Invalid query embedding")
    finally:
        event("query_embedding", duration_ms=round((perf_counter() - start) * 1000, 2))

    distance = TrekEmbedding.embedding.cosine_distance(vector)
    statement = (select(Trek).join(TrekEmbedding, Trek.id == TrekEmbedding.trek_id)
                 .where(Trek.embedding_status == "ready", distance <= max_distance)
                 .order_by(distance, Trek.id).limit(top_k))
    return list(await db.scalars(statement))
