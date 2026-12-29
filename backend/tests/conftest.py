import os
import sys
import uuid
from contextlib import ExitStack

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import async_sessionmaker

from tests.bootstrap import IsolationError, NetworkGuard, secure_process
from tests.providers import configure_test_app

# Test modules import endpoints during collection, before fixtures can run.
if "app.core.config" in sys.modules or "app.main" in sys.modules:
    raise IsolationError("Application loaded before test isolation")
if any(k in os.environ for k in ("TREK_TEST_RUN", "TEST_DATABASE_URL", "TEST_REDIS_URL")):
    targets, guard = secure_process()
else:
    targets, guard = None, NetworkGuard()
    sys.addaudithook(guard)

isolation = ExitStack()
configure_test_app(isolation, targets)

from app.main import app
from app.core.limiter import LoginRateLimit, RegisterRateLimit, ChatRateLimit
from app.db import session as database
from app.models.user import User
from app.core.security import hash_password
from tests.helpers import get_token
from tests.provision import verified_engine


def pytest_collection_modifyitems(items):
    for item in items:
        if "test_engine" in item.fixturenames:
            item.add_marker(pytest.mark.integration)


def pytest_sessionfinish(session):
    if guard.attempts:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_unconfigure():
    isolation.close()


@pytest.fixture(scope="session")
async def test_engine():
    if targets is None:
        pytest.fail("Database tests require python backend/run_tests.py")
    engine = await verified_engine(targets)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture()
def independent_sessions(test_engine, monkeypatch):
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    monkeypatch.setattr(database, "async_session", factory)
    return factory


@pytest.fixture()
async def db(test_engine):
    # Session commits release savepoints. The outer transaction owns cleanup.
    async with test_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            factory = async_sessionmaker(
                connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
            )
            async with factory() as session:
                yield session
        finally:
            await transaction.rollback()


@pytest.fixture()
async def client(db, monkeypatch):
    async def override_get_db():
        yield db

    async def no_limit():
        pass

    overrides = app.dependency_overrides
    monkeypatch.setitem(overrides, database.get_db, override_get_db)
    monkeypatch.setitem(overrides, LoginRateLimit, no_limit)
    monkeypatch.setitem(overrides, RegisterRateLimit, no_limit)
    monkeypatch.setitem(overrides, ChatRateLimit, no_limit)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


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
