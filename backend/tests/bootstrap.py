"""Test process guards. No application or provider imports at module level."""
import ipaddress
import os
import re
import socket
import sys
from dataclasses import dataclass, field


class IsolationError(RuntimeError):
    """Never include URLs, passwords or environment contents in diagnostics."""


@dataclass(frozen=True, repr=False)
class Targets:
    run: str
    database: str
    redis: str


def validate(env):
    run = env.get("TREK_TEST_RUN", "")
    if not re.fullmatch(r"[a-f0-9]{32}", run):
        raise IsolationError("Use the isolated backend test runner")

    # Match the complete DSNs, rejecting alternate drivers, query parameters
    # (including host overrides), credentials, hosts and ports before DNS.
    database = f"postgresql://trek_runner:{run}@test-db:5432/trek_test"
    redis = f"redis://:{run}@test-redis:6379/0"
    if env.get("TEST_DATABASE_URL") != database or env.get("TEST_REDIS_URL") != redis:
        raise IsolationError("Missing or unsafe dedicated test targets")
    return Targets(run, database, redis)


@dataclass
class NetworkGuard:
    """Restrict DNS and socket destinations, including calls in worker threads."""

    endpoints: set = field(default_factory=set)
    attempts: int = 0

    def __call__(self, event, args):
        if event == "socket.getaddrinfo":
            if args[0] in ("test-db", "test-redis"):
                return
        elif event == "socket.connect":
            address = args[1]
            # Windows asyncio creates its wake-up pipe via a loopback socket pair.
            if sys.platform == "win32" and sys._getframe(1).f_code is socket.socketpair.__code__:
                return
            if isinstance(address, tuple) and address[:2] in self.endpoints:
                return
        elif event not in ("socket.gethostbyname", "socket.gethostbyaddr",
                            "socket.sendto", "socket.sendmsg"):
            return
        self.attempts += 1
        raise IsolationError("Network access outside isolated test services blocked")


def secure_process():
    targets = validate(os.environ)
    if "app.core.config" in sys.modules or "app.main" in sys.modules:
        raise IsolationError("Application loaded before test isolation")
    if not os.path.isfile("/.dockerenv"):
        raise IsolationError("Run tests inside the disposable Docker project")

    guard = NetworkGuard()
    sys.addaudithook(guard)
    for host, port in (("test-db", 5432), ("test-redis", 6379)):
        addresses = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        ips = {entry[4][0] for entry in addresses}
        if len(ips) != 1:
            raise IsolationError("Expected one test service address")
        ip = ipaddress.ip_address(ips.pop())
        if not ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_unspecified:
            raise IsolationError("Test services must use a private Docker network")
        guard.endpoints.add((str(ip), port))
    return targets, guard
