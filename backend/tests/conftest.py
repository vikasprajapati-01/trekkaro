import pytest
import uuid
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from fastapi import Request, Response

from app.main import app
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.core.security import hash_password
from tests.helpers import get_token, auth


@pytest.fixture()
async def connection():
    """Fresh async connection for each test."""
    db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://", 1).split("?")[0]
    engine = create_async_engine(db_url, echo=False, connect_args={"ssl": "require"})
    async with engine.connect() as conn:
        yield conn
    await engine.dispose()


@pytest.fixture(autouse=True)
async def transaction(connection):
    """Wrap every test in a transaction that is always rolled back."""
    await connection.begin_nested()
    yield
    await connection.rollback()


@pytest.fixture()
async def db(connection, transaction):
    """AsyncSession bound to the test connection — commit() is a no-op flush."""
    session_factory = async_sessionmaker(
        bind=connection, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        async def safe_commit():
            await session.flush()
        session.commit = safe_commit
        yield session


@pytest.fixture(scope="session", autouse=True)
async def init_limiter():
    """Override rate-limit dependencies so they are no-ops in tests."""
    from app.core.limiter import LoginRateLimit, RegisterRateLimit

    async def _noop(request: Request, response: Response):
        pass

    app.dependency_overrides[LoginRateLimit] = _noop
    app.dependency_overrides[RegisterRateLimit] = _noop
    yield
    app.dependency_overrides.pop(LoginRateLimit, None)
    app.dependency_overrides.pop(RegisterRateLimit, None)


@pytest.fixture()
async def client(db):
    """HTTPX test client with DB override."""
    async def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c
    app.dependency_overrides.pop(get_db, None)  # only remove get_db


@pytest.fixture()
async def normal_user(db):
    user = User(
        id=uuid.uuid4(),
        email="user@example.com",
        password_hash=hash_password("Pass123!"),
        name="Test User",
        role="user",
        email_verified=True,
    )
    db.add(user)
    await db.flush()
    return user


@pytest.fixture()
async def admin_user(db):
    user = User(
        id=uuid.uuid4(),
        email="admin@example.com",
        password_hash=hash_password("Admin123!"),
        name="Admin User",
        role="admin",
        email_verified=True,
    )
    db.add(user)
    await db.flush()
    return user


@pytest.fixture()
async def user_token(client, normal_user):
    return await get_token(client, "user@example.com", "Pass123!")


@pytest.fixture()
async def admin_token(client, admin_user):
    return await get_token(client, "admin@example.com", "Admin123!")


@pytest.fixture()
async def test_trek(db):
    from app.models.trek import Trek
    import datetime
    trek = Trek(
        id=uuid.uuid4(),
        name="Everest Base Camp",
        description="Classic high-altitude trek",
        difficulty="hard",
        duration_days=14,
        altitude=5364,
        season="Spring",
        region="Nepal",
        tags="himalaya",
    )
    db.add(trek)
    await db.flush()
    return trek


@pytest.fixture()
async def test_batch(db, test_trek):
    from app.models.trek_batch import TrekBatch
    import datetime
    batch = TrekBatch(
        id=uuid.uuid4(),
        trek_id=test_trek.id,
        start_date=datetime.date.today() + datetime.timedelta(days=30),
        end_date=datetime.date.today() + datetime.timedelta(days=44),
        price=5000,
        seats_total=10,
        seats_available=10,
    )
    db.add(batch)
    await db.flush()
    return batch