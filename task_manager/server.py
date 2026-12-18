"""MCP server exposing a personal task manager backed by SQLite.

Run locally over stdio (for Claude Desktop / Cursor):
    python -m task_manager.server
"""

from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from task_manager.db import TaskStore

mcp = FastMCP(
    "task-manager",
    instructions="Create, list, search, complete and delete tasks in a personal task list.",
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False,
    ),
)
store = TaskStore()


@mcp.tool()
def add_task(
    title: str,
    description: str = "",
    priority: str = "medium",
    due_date: str | None = None,
) -> dict:
    """Create a task. priority is low, medium or high. due_date is optional, formatted YYYY-MM-DD."""
    return store.add_task(
        title=title,
        description=description,
        priority=priority,
        due_date=due_date,
    )


@mcp.tool()
def list_tasks(status: str | None = None, priority: str | None = None) -> list[dict]:
    """List tasks, optionally filtered by status (todo or done) and/or priority.

    Open tasks come first, high priority before lower, and dated tasks by due date.
    """
    return store.list_tasks(status=status, priority=priority)


@mcp.tool()
def search_tasks(query: str) -> list[dict]:
    """Find tasks whose title or description contains the query text."""
    return store.search_tasks(query)


@mcp.tool()
def complete_task(task_id: int) -> dict:
    """Mark a task as done using its id."""
    task = store.complete_task(task_id)
    if task is None:
        raise ValueError(f"No task with id {task_id}")
    return task


@mcp.tool()
def delete_task(task_id: int) -> str:
    """Permanently delete a task using its id."""
    if not store.delete_task(task_id):
        raise ValueError(f"No task with id {task_id}")
    return f"Deleted task {task_id}"


@mcp.resource("tasks://summary")
def task_summary() -> str:
    """Counts of open, completed and overdue tasks."""
    return json.dumps(store.summary(), indent=2)


if __name__ == "__main__":
    mcp.run()  # stdio transport by default