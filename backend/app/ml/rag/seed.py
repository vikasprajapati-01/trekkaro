"""Bounded embedding recovery. Requires explicit provider authorization."""
import argparse
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, or_
from sqlalchemy.dialects.postgresql import insert

from app.db.session import async_session
from app.models.trek import Trek
from app.models.trek_embedding import TrekEmbedding
from app.ml.rag.embedder import build_trek_content, embed_text, valid_vector


async def sync_one(db, trek_id):
    now = datetime.now(timezone.utc)
    trek = await db.get(Trek, trek_id, with_for_update=True, populate_existing=True)
    if not trek or trek.embedding_status == "ready" or (
        trek.embedding_claim and trek.embedding_claim > now - timedelta(minutes=5)
    ):
        await db.commit()
        return "skipped"
    content = build_trek_content(trek)
    trek.embedding_claim = now
    trek.embedding_status = "processing"
    await db.commit()

    try:
        vector = await asyncio.wait_for(asyncio.to_thread(embed_text, content), 12)
        if not valid_vector(vector):
            raise ValueError("Invalid embedding")
    except Exception as error:
        logging.warning("embedding_failed category=%s", type(error).__name__)
        vector = None

    trek = await db.get(Trek, trek_id, with_for_update=True, populate_existing=True)
    if not trek or trek.embedding_claim != now:
        await db.commit()
        return "superseded"
    if vector is not None:
        statement = insert(TrekEmbedding).values(trek_id=trek_id, content=content, embedding=vector)
        await db.execute(statement.on_conflict_do_update(
            index_elements=["trek_id"], set_={"content": content, "embedding": vector}
        ))
    trek.embedding_claim = None
    trek.embedding_status = "ready" if vector is not None else "failed"
    await db.commit()
    return trek.embedding_status


async def seed(limit, retry):
    async with async_session() as db:
        states = ["pending", "failed"] if retry else ["pending"]
        due = or_(Trek.embedding_status.in_(states),
                  Trek.embedding_claim < datetime.now(timezone.utc) - timedelta(minutes=5))
        ids = list(await db.scalars(select(Trek.id).where(due).order_by(Trek.id).limit(limit)))
        for trek_id in ids:
            status = await sync_one(db, trek_id)
            print(trek_id, status)
            if status == "failed":
                raise SystemExit("Stopped after provider failure")
            await asyncio.sleep(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-provider", action="store_true", required=True)
    parser.add_argument("--retry", action="store_true")
    parser.add_argument("--limit", type=int, default=1, choices=range(1, 21))
    args = parser.parse_args()
    asyncio.run(seed(args.limit, args.retry))
