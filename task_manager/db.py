"""SQLite persistence layer for the task manager.

All SQL lives here so the MCP layer (server.py) stays thin and the
storage logic can be unit-tested without starting a server.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterator

PRIORITIES = ("low", "medium", "high")
STATUSES = ("todo", "done")

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT    NOT NULL,
    description  TEXT    NOT NULL DEFAULT '',
    priority     TEXT    NOT NULL DEFAULT 'medium'
                         CHECK (priority IN ('low', 'medium', 'high')),
    status       TEXT    NOT NULL DEFAULT 'todo'
                         CHECK (status IN ('todo', 'done')),
    due_date     TEXT,
    created_at   TEXT    NOT NULL,
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks (status);
"""

DEFAULT_DB_PATH = os.environ.get("TASKS_DB_PATH", "data/tasks.db")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class TaskStore:
    """Thin repository over a single SQLite file."""

    def __init__(self, db_path: str | os.PathLike = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ----- validation -------------------------------------------------

    @staticmethod
    def _validate(title: str, priority: str, due_date: str | None) -> None:
        if not title or not title.strip():
            raise ValueError("title must not be empty")
        if priority not in PRIORITIES:
            raise ValueError(f"priority must be one of {PRIORITIES}")
        if due_date is not None:
            try:
                date.fromisoformat(due_date)
            except ValueError as exc:
                raise ValueError("due_date must be in YYYY-MM-DD format") from exc

    # ----- writes -----------------------------------------------------

    def add_task(
        self,
        title: str,
        description: str = "",
        priority: str = "medium",
        due_date: str | None = None,
    ) -> dict:
        title = title.strip()
        self._validate(title, priority, due_date)
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO tasks (title, description, priority, due_date, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (title, description.strip(), priority, due_date, _utc_now()),
            )
            task_id = cur.lastrowid
        return self.get_task(task_id)

    def complete_task(self, task_id: int) -> dict | None:
        """Mark a task done. Idempotent: keeps the original completion time."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE tasks SET status = 'done', "
                "completed_at = COALESCE(completed_at, ?) WHERE id = ?",
                (_utc_now(), task_id),
            )
        return self.get_task(task_id)

    def delete_task(self, task_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            return cur.rowcount > 0

    # ----- reads ------------------------------------------------------

    def get_task(self, task_id: int) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return dict(row) if row else None

    def list_tasks(self, status: str | None = None, priority: str | None = None) -> list[dict]:
        clauses: list[str] = []
        params: list[str] = []
        if status is not None:
            if status not in STATUSES:
                raise ValueError(f"status must be one of {STATUSES}")
            clauses.append("status = ?")
            params.append(status)
        if priority is not None:
            if priority not in PRIORITIES:
                raise ValueError(f"priority must be one of {PRIORITIES}")
            clauses.append("priority = ?")
            params.append(priority)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT * FROM tasks {where}
            ORDER BY
                status = 'done',                       -- open tasks first
                CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                due_date IS NULL,                      -- dated tasks before undated
                due_date,
                id
        """
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def search_tasks(self, query: str) -> list[dict]:
        # Escape LIKE wildcards so "%" or "_" are matched literally.
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        sql = """
            SELECT * FROM tasks
            WHERE title LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\'
            ORDER BY id
        """
        with self._connect() as conn:
            rows = conn.execute(sql, (pattern, pattern)).fetchall()
        return [dict(r) for r in rows]

    def summary(self) -> dict:
        today = date.today().isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS n FROM tasks GROUP BY status"
            ).fetchall()
            overdue = conn.execute(
                "SELECT COUNT(*) FROM tasks "
                "WHERE status = 'todo' AND due_date IS NOT NULL AND due_date < ?",
                (today,),
            ).fetchone()[0]
        counts = {s: 0 for s in STATUSES}
        counts.update({r["status"]: r["n"] for r in rows})
        counts["overdue"] = overdue
        return counts