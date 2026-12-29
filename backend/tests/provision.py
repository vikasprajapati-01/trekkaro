"""Validate the disposable cluster before giving Alembic or pytest a connection."""
import asyncio

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from tests.bootstrap import IsolationError, secure_process


def migrate(connection, config):
    config.attributes["connection"] = connection
    command.upgrade(config, "head")


async def verified_engine(targets, *, upgrade=False):
    # NullPool avoids carrying asyncpg connections across pytest event loops.
    engine = create_async_engine(
        targets.database.replace("postgresql://", "postgresql+asyncpg://", 1),
        connect_args={"ssl": False}, echo=False, poolclass=NullPool,
    )
    async with Redis.from_url(targets.redis, socket_connect_timeout=5) as redis:
        if not await redis.ping():
            raise IsolationError("Test Redis unavailable")

    config = Config("alembic.ini")
    async with engine.begin() as conn:
        # Set at server start, independently of the runner's DSN.
        isolated = await conn.scalar(text("""
            SELECT current_setting('trek.test_run', true) = :run
               AND current_user = 'trek_runner'
               AND current_database() = 'trek_test'
               AND NOT (SELECT rolsuper FROM pg_roles WHERE rolname = current_user)
               AND EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')
        """), {"run": targets.run})
        if not isolated:
            raise IsolationError("PostgreSQL marker, role or extension check failed")
        if upgrade:
            if await conn.scalar(text("SELECT EXISTS (SELECT FROM pg_tables WHERE schemaname = 'public')")):
                raise IsolationError("Expected a fresh database for migration verification")
            await conn.run_sync(migrate, config)

        head = ScriptDirectory.from_config(config).get_current_head()
        version = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar_one()
        vector_type = await conn.scalar(text("""
            SELECT format_type(atttypid, atttypmod) FROM pg_attribute
             WHERE attrelid = 'trek_embeddings'::regclass AND attname = 'embedding'
        """))
        if not head or version != head or vector_type != "vector(768)":
            raise IsolationError("Migration head or vector column verification failed")
    return engine


async def main():
    targets, guard = secure_process()
    engine = await verified_engine(targets, upgrade=True)
    await engine.dispose()
    if guard.attempts:
        raise IsolationError("Unexpected network access during migration")
    print("Verified fresh Alembic head, vector(768) and isolated Redis.")


if __name__ == "__main__":
    asyncio.run(main())
