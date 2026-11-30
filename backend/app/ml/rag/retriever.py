"""
Finds the top-k most relevant treks for a query using pgvector cosine similarity.

Why cosine similarity: query and document embeddings are unit-normalised by
the Gemini API, so cosine similarity == dot product — fast and accurate.
"""

import asyncio
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.trek import Trek
from app.models.trek_embedding import TrekEmbedding
from app.ml.rag.embedder import embed_query


async def retrieve(query: str, db: AsyncSession, top_k: int = 3) -> list[Trek]:
    """
    Embed the query, then find the top_k trek_embeddings by cosine similarity.
    Returns the full Trek ORM objects.
    """
    # Embed the query in a thread (google-generativeai is sync)
    query_vec = await asyncio.to_thread(embed_query, query)

    # pgvector operator: <=> is cosine distance (lower = more similar)
    # We cast the Python list to a vector literal for the query.
    vec_literal = "[" + ",".join(str(x) for x in query_vec) + "]"

    result = await db.execute(
        select(TrekEmbedding)
        .order_by(text(f"embedding <=> '{vec_literal}'::vector"))
        .limit(top_k)
    )
    embeddings = result.scalars().all()

    if not embeddings:
        return []

    trek_ids = [e.trek_id for e in embeddings]
    treks_result = await db.execute(select(Trek).where(Trek.id.in_(trek_ids)))
    treks_by_id = {t.id: t for t in treks_result.scalars().all()}

    # Return in similarity order (embeddings list is already ordered)
    return [treks_by_id[e.trek_id] for e in embeddings if e.trek_id in treks_by_id]