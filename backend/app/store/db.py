"""SQLite connection helpers and schema setup.

We use Python's built-in ``sqlite3`` directly (no ORM) so the actual database
commands stay visible and debuggable. SQLite keeps the whole database in a
single file on disk, so there is no separate database server to run.
"""

from __future__ import annotations

import sqlite3

# Schema for the tables the app uses. ``IF NOT EXISTS`` makes ``init_db`` safe
# to call on every startup. Only ``preferences`` exists so far; the snapshot,
# digest, and alert tables arrive with the chunks that need them.
SCHEMA = """
CREATE TABLE IF NOT EXISTS preferences (
    id                       INTEGER PRIMARY KEY CHECK (id = 1),
    teams                    TEXT    NOT NULL DEFAULT '[]',
    max_price                REAL,
    matchup_vs_price_weight  REAL    NOT NULL DEFAULT 0.5,
    email                    TEXT,
    raw_text                 TEXT,
    updated_at               TEXT    NOT NULL
);
"""


def connect(db_path: str) -> sqlite3.Connection:
    """Open a connection. ``row_factory`` lets us read columns by name."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str) -> None:
    """Create tables if they don't already exist. Safe to call repeatedly."""
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
