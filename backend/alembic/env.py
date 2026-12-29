import asyncio
from logging.config import fileConfig

from alembic import context
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.db.base import Base
from app.models import (
    booking, itinerary_stop, participant, planned_trek, planned_trek_like,
    planned_trek_participant, refresh_token, review, trek, trek_batch,
    trek_embedding, user, wishlist,
)


class MigrationSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str


config = context.config
if config.config_file_name and "connection" not in config.attributes:
    fileConfig(config.config_file_name)


def database_url():
    url = make_url(MigrationSettings().database_url)
    return url.set(drivername="postgresql+asyncpg", query={})


def migrate(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_online():
    engine = create_async_engine(database_url(), connect_args={"ssl": "require"})
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    context.configure(url=database_url(), target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
elif "connection" in config.attributes:
    # The test provisioner has already checked this connection's identity.
    migrate(config.attributes["connection"])
else:
    asyncio.run(run_online())
