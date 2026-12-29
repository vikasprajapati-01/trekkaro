"""Request correlation without logging user input, path parameters or query strings."""
from contextvars import ContextVar
import json
import logging
from time import perf_counter
from uuid import uuid4

from starlette.datastructures import MutableHeaders

request_id = ContextVar("request_id", default=None)
logger = logging.getLogger("uvicorn.error")


def event(name, **fields):
    logger.info(json.dumps(dict(event=name, request_id=request_id.get(), **fields)))


class RequestLog:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        token = request_id.set(uuid4().hex)
        start = perf_counter()
        status = 500

        async def respond(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id.get()
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Cache-Control"] = "private, no-store"
            await send(message)

        try:
            await self.app(scope, receive, respond)
        finally:
            event("request", method=scope["method"], route=getattr(scope.get("route"), "path", "unknown"),
                  status=status, category="server" if status >= 500 else "client" if status >= 400 else "ok",
                  duration_ms=round((perf_counter() - start) * 1000, 2))
            request_id.reset(token)
