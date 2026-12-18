"""ASGI entry point for hosting the MCP server over HTTP.

Wraps FastMCP's Streamable HTTP app with a bearer-token check so the
public URL is not open to everyone. Run locally with:
    MCP_API_KEY=dev-secret uvicorn task_manager.http_app:app --port 8000
"""

from __future__ import annotations

import hmac
import os

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from task_manager.server import mcp

API_KEY = os.environ.get("MCP_API_KEY", "")


class BearerAuthMiddleware:
    """Rejects HTTP requests that lack the expected bearer token.

    /health stays open so hosting platforms can probe the service.
    """

    def __init__(self, app: ASGIApp, api_key: str) -> None:
        if not api_key:
            raise RuntimeError("MCP_API_KEY must be set before starting the HTTP server")
        self.app = app
        self.api_key = api_key

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Lifespan and websocket events pass straight through.
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        if scope["path"] == "/health":
            await JSONResponse({"status": "ok"})(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        auth = headers.get(b"authorization", b"").decode("latin-1")
        token = auth[len("Bearer "):] if auth.startswith("Bearer ") else ""

        # Constant-time comparison to avoid timing attacks.
        if not hmac.compare_digest(token.encode(), self.api_key.encode()):
            await JSONResponse({"error": "unauthorized"}, status_code=401)(scope, receive, send)
            return

        await self.app(scope, receive, send)


app = BearerAuthMiddleware(mcp.streamable_http_app(), API_KEY)