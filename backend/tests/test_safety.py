"""Pure guard tests: no application imports, network access or test database."""
import unittest
from unittest.mock import AsyncMock, patch

from tests.bootstrap import IsolationError, NetworkGuard, validate


class TestIsolation(unittest.TestCase):
    def setUp(self):
        run = "a" * 32
        self.env = {
            "TREK_TEST_RUN": run,
            "TEST_DATABASE_URL": f"postgresql://trek_runner:{run}@test-db:5432/trek_test",
            "TEST_REDIS_URL": f"redis://:{run}@test-redis:6379/0",
        }

    def test_explicit_targets_only(self):
        targets = validate(dict(self.env, DATABASE_URL="ignored", REDIS_URL="ignored"))
        self.assertEqual(targets.database, self.env["TEST_DATABASE_URL"])
        self.assertEqual(targets.redis, self.env["TEST_REDIS_URL"])

    def test_missing_configuration_cannot_fall_back(self):
        for key in self.env:
            with self.subTest(missing=key), self.assertRaises(IsolationError):
                env = dict(self.env, DATABASE_URL="unsafe", REDIS_URL="unsafe")
                del env[key]
                validate(env)

    def test_reject_other_databases_even_with_test_name(self):
        valid = self.env["TEST_DATABASE_URL"]
        for url in (
            valid.replace("test-db", "database.invalid"),
            valid.replace("test-db", "localhost"),
            valid.replace("trek_runner", "postgres"),
            valid + "?host=database.invalid",
            valid.replace("5432", "5433"),
            "sqlite:///trek_test",
        ):
            with self.assertRaises(IsolationError):
                validate(dict(self.env, TEST_DATABASE_URL=url))

    def test_reject_other_redis_instances(self):
        for url in ("redis://localhost:6379/0", "redis://redis.invalid/0",
                    self.env["TEST_REDIS_URL"] + "?db=1"):
            with self.assertRaises(IsolationError):
                validate(dict(self.env, TEST_REDIS_URL=url))

    def test_wrong_run_cannot_reuse_targets(self):
        with self.assertRaises(IsolationError):
            validate(dict(self.env, TREK_TEST_RUN="b" * 32))

    def test_guard_limits_dns_and_socket_pairs(self):
        guard = NetworkGuard({("172.25.0.2", 5432)})
        guard("socket.getaddrinfo", ("test-db", 5432))
        guard("socket.connect", (None, ("172.25.0.2", 5432)))
        for event, args in (
            ("socket.getaddrinfo", ("provider.invalid", 443)),
            ("socket.connect", (None, ("172.25.0.2", 443))),
            ("socket.connect", (None, ("127.0.0.1", 5432))),
            ("socket.connect", (None, ("192.0.2.1", 6379))),
            ("socket.sendto", (None, ("192.0.2.1", 53))),
        ):
            with self.assertRaises(IsolationError):
                guard(event, args)
        self.assertEqual(guard.attempts, 5)


class TestMigrationGuard(unittest.IsolatedAsyncioTestCase):
    async def test_unsafe_or_nonempty_database_never_runs_alembic(self):
        from tests import provision

        for checks in ([False], [None], [True, True]):
            with self.subTest(checks=checks), \
                    patch.object(provision, "create_async_engine") as engine, \
                    patch.object(provision.Redis, "from_url") as redis:
                redis.return_value.__aenter__.return_value.ping = AsyncMock(return_value=True)
                connection = engine.return_value.begin.return_value.__aenter__.return_value
                connection.scalar = AsyncMock(side_effect=checks)
                connection.run_sync = AsyncMock()
                with self.assertRaises(IsolationError):
                    await provision.verified_engine(unittest.mock.Mock(), upgrade=True)
                connection.run_sync.assert_not_called()
