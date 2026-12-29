from unittest.mock import patch

from sqlalchemy import select
from app.ml.rag.seed import sync_one
from app.models.trek_embedding import TrekEmbedding
from tests.helpers import auth


async def test_recovery_edit_and_delete(db, client, admin_token, test_trek):
    key = test_trek.id
    with patch("app.ml.rag.seed.embed_text", side_effect=TimeoutError):
        assert await sync_one(db, key) == "failed"
    with patch("app.ml.rag.seed.embed_text", return_value=[1.] + [0.] * 767) as provider:
        assert await sync_one(db, key) == "ready"
        assert await sync_one(db, key) == "skipped"
        provider.assert_called_once()
        path = f"/api/v1/admin/treks/{key}"
        update = await client.put(path, headers=auth(admin_token), json={"season": "Monsoon"})
        assert update.json()["embedding_status"] == "pending"
        assert await sync_one(db, key) == "ready"
        query = select(TrekEmbedding).where(TrekEmbedding.trek_id == key)
        assert "Monsoon" in (await db.execute(query)).scalar_one().content
        assert (await client.delete(path, headers=auth(admin_token))).status_code == 204
        assert await db.scalar(query) is None
