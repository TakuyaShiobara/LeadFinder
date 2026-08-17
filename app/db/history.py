"""SQLite-backed audit log of each collection run."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from app.config import get_settings

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    area TEXT NOT NULL,
    business_type TEXT NOT NULL,
    requested_count INTEGER NOT NULL,
    investigated_count INTEGER NOT NULL,
    new_count INTEGER NOT NULL,
    skipped_duplicate_count INTEGER NOT NULL,
    spreadsheet_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _db_path() -> Path:
    return Path(get_settings().DATABASE_PATH)


@contextmanager
def _connect():
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.execute(_SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def record_run(
    area: str,
    business_type: str,
    requested_count: int,
    investigated_count: int,
    new_count: int,
    skipped_duplicate_count: int,
    spreadsheet_id: str,
) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO runs (
                area, business_type, requested_count, investigated_count,
                new_count, skipped_duplicate_count, spreadsheet_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                area,
                business_type,
                requested_count,
                investigated_count,
                new_count,
                skipped_duplicate_count,
                spreadsheet_id,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )


def recent_runs(limit: int = 20) -> list[dict]:
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(row) for row in rows]
