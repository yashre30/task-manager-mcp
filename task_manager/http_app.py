"""ASGI entry point for hosting the MCP server over HTTP.

Public routes:
    /        landing page describing the project
    /health  service status

Protected route:
    /mcp     MCP endpoint, requires "Authorization: Bearer <MCP_API_KEY>"
"""

from __future__ import annotations

import hmac
import os

from starlette.responses import HTMLResponse, JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from task_manager.server import mcp

API_KEY = os.environ.get("MCP_API_KEY", "")

LANDING_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Personal Task Manager MCP Server</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; max-width: 760px;
           margin: 40px auto; padding: 0 20px; line-height: 1.6; color: #222; }
    h1 { margin-bottom: 4px; }
    h2 { margin-top: 32px; }
    .muted { color: #666; }
    code { background: #f2f2f2; padding: 2px 6px; border-radius: 4px; }
    table { border-collapse: collapse; width: 100%; }
    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
    a { color: #0b5cad; }
  </style>
</head>
<body>
  <h1>Personal Task Manager MCP Server</h1>
  <p class="muted">A Model Context Protocol (MCP) server that lets an AI assistant
     create, search, complete and delete tasks stored in SQLite.</p>

  <p>
    <a href="https://github.com/yashre30/task-manager-mcp">Source code on GitHub</a>
  </p>

  <h2>What it does</h2>
  <p>An AI client such as Claude connects to this server over MCP. The client calls
     tools like <code>add_task</code> and <code>list_tasks</code>, and the server
     validates the input and runs the matching SQLite queries.</p>

  <h2>Tools</h2>
  <table>
    <tr><th>Name</th><th>Purpose</th></tr>
    <tr><td><code>add_task</code></td><td>Create a task with priority and optional due date</td></tr>
    <tr><td><code>list_tasks</code></td><td>List tasks, filtered by status or priority</td></tr>
    <tr><td><code>search_tasks</code></td><td>Find tasks by text in the title or description</td></tr>
    <tr><td><code>complete_task</code></td><td>Mark a task as done</td></tr>
    <tr><td><code>delete_task</code></td><td>Delete a task</td></tr>
    <tr><td><code>tasks://summary</code></td><td>Resource with open, done and overdue counts</td></tr>
  </table>

  <h2>Tech stack</h2>
  <p>Python, SQLite, MCP Python SDK (FastMCP), Uvicorn, Starlette, pytest, Docker,
     hosted on Render.</p>

  <h2>Endpoints</h2>
  <ul>
    <li><code>/health</code>: service status (public)</li>
    <li><code>/mcp</code>: MCP endpoint (requires an API key)</li>
  </ul>
  <p class="muted">The MCP endpoint is protected by a bearer token, so it doesn't
     return data to anonymous visitors.</p>
</body>
</html>
"""


class BearerAuthMiddleware:
    """Serves public pages and rejects protected HTTP requests without the token."""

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

        path = scope["path"]

        if path == "/" and scope["method"] == "GET":
            await HTMLResponse(LANDING_PAGE)(scope, receive, send)
            return

        if path == "/health":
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