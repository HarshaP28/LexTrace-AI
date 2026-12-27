"""SQLite connection management with WAL mode, foreign keys, and schema bootstrap."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(db_path: Path) -> sqlite3.Connection:
    """Create a properly configured SQLite connection."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


@contextmanager
def get_connection(db_path: Path) -> Generator[sqlite3.Connection, None, None]:
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path) -> None:
    """Apply schema idempotently."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection(db_path) as conn:
        conn.executescript(schema_sql)


def health_check(db_path: Path) -> tuple[bool, str]:
    try:
        with get_connection(db_path) as conn:
            row = conn.execute("SELECT sqlite_version() AS v").fetchone()
            fts = conn.execute(
                "SELECT count(*) AS c FROM sqlite_master WHERE type='table' AND name='sections_fts'"
            ).fetchone()
            if not fts or fts["c"] != 1:
                return False, "sections_fts virtual table missing"
            return True, f"SQLite {row['v']} (FTS5 ready)"
    except Exception as exc:
        return False, str(exc)
