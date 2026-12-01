"""Bound API request bodies and apply a process-local token bucket."""

import json
from collections import OrderedDict
from time import monotonic

from starlette.datastructures import Headers, MutableHeaders


class ApiGuard:
    def __init__(self, app, limit=120, maximum_bytes=16_384):
        self.app = app
        self.limit = limit
        self.maximum_bytes = maximum_bytes
        self.clients = OrderedDict()
        self.global_bucket = (limit * 8, monotonic())

    @staticmethod
    def take(bucket, capacity, now):
        tokens, last = bucket
        tokens = min(capacity, tokens + (now - last) * capacity / 60)
        return (max(0, tokens - 1), now), tokens >= 1

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def secured(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                headers["Permissions-Policy"] = (
                    "camera=(), microphone=(), geolocation=()"
                )
                headers["Content-Security-Policy"] = (
                    "default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; "
                    "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
                )
                if scope["path"].startswith("/api/"):
                    headers["Cache-Control"] = "no-store"
            await send(message)

        async def reject(status, detail):
            body = json.dumps({"error": detail}).encode()
            await secured(
                {
                    "type": "http.response.start",
                    "status": status,
                    "headers": [(b"content-type", b"application/json")],
                }
            )
            await secured({"type": "http.response.body", "body": body})

        if not scope["path"].startswith("/api/") or scope["path"] == "/api/health":
            return await self.app(scope, receive, secured)
        now = monotonic()
        client = (scope.get("client") or ("local",))[0]
        bucket = self.clients.pop(client, (self.limit, now))
        self.clients[client], allowed = self.take(bucket, self.limit, now)
        self.global_bucket, global_allowed = self.take(
            self.global_bucket, self.limit * 8, now
        )
        if len(self.clients) > 2048:
            self.clients.popitem(last=False)
        if not allowed or not global_allowed:
            return await reject(429, "Request limit reached. Retry in a moment.")
        if scope["method"] in {"POST", "PATCH", "PUT"}:
            headers = Headers(scope=scope)
            if headers.get("X-Nivaaran-Request") != "1":
                return await reject(403, "Workspace request header required")
            if (
                headers.get("content-type", "").split(";")[0].strip().lower()
                != "application/json"
            ):
                return await reject(415, "Send an application/json request")
            body = bytearray()
            more = True
            while more:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                body.extend(message.get("body", b""))
                if len(body) > self.maximum_bytes:
                    return await reject(413, "Request body exceeds 16 KiB")
                more = message.get("more_body", False)

            async def replay():
                return {"type": "http.request", "body": bytes(body)}

            return await self.app(scope, replay, secured)
        return await self.app(scope, receive, secured)
