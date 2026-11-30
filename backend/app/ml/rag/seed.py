"""
One-off script: embed all existing treks and store in trek_embeddings.

Run from backend/ with venv active:
    python -m app.ml.rag.seed
"""

import asyncio
from sqlalchemy import select
from app.db.session import async_session
from app.models.trek import Trek
from app.models.trek_embedding import TrekEmbedding
from app.ml.rag.embedder import embed_text, build_trek_content


async def seed():
    async with async_session() as db:
        result = await db.execute(select(Trek))
        treks = result.scalars().all()
        print(f"Embedding {len(treks)} treks...")

        for trek in treks:
            content = build_trek_content(trek)
            embedding = await asyncio.to_thread(embed_text, content)

            # Upsert: delete existing row if present, then insert fresh
            existing = await db.execute(
                select(TrekEmbedding).where(TrekEmbedding.trek_id == trek.id)
            )
            row = existing.scalar_one_or_none()
            if row:
                row.content = content
                row.embedding = embedding
            else:
                db.add(TrekEmbedding(trek_id=trek.id, content=content, embedding=embedding))

            await db.commit()
            print(f"  ✓ {trek.name}")

    print("Done.")


if __name__ == "__main__":
    asyncio.run(seed())