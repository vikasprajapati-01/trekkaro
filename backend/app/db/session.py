from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.core.config import settings

# Neon's URL is psycopg2-style (postgresql://...?sslmode=require).
# asyncpg needs the +asyncpg driver and doesn't accept sslmode as a query param,
# so we strip the query string and pass SSL via connect_args instead.
db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://", 1).split("?")[0]

engine = create_async_engine(db_url, echo=False, connect_args={"ssl": "require"})
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

async def get_db():
    async with async_session() as session:
        yield session