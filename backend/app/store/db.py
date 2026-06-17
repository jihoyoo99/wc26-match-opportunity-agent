"""SQLite connection helpers and schema setup.

We use Python's built-in ``sqlite3`` directly (no ORM) so the actual database
commands stay visible and debuggable. SQLite keeps the whole database in a
single file on disk, so there is no separate database server to run.
"""

from __future__ import annotations

import sqlite3

# Schema for the tables the app uses. ``IF NOT EXISTS`` makes ``init_db`` safe
# to call on every startup, and adding a new table here never disturbs existing
# data. ``snapshots`` records the full ranked list of every run (the dashboard
# reads the latest); ``digests`` logs what was actually emailed; ``alerts_sent``
# is the dedupe ledger, keyed per (slot_id, team) so a new team of interest
# entering a slot's candidate set re-alerts while an unchanged slot stays quiet.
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

CREATE TABLE IF NOT EXISTS snapshots (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at         TEXT    NOT NULL,
    opportunities  TEXT    NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS digests (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at             TEXT    NOT NULL,
    subject            TEXT    NOT NULL,
    text               TEXT    NOT NULL,
    html               TEXT    NOT NULL,
    opportunity_count  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS alerts_sent (
    slot_id        TEXT NOT NULL,
    team           TEXT NOT NULL,
    first_sent_at  TEXT NOT NULL,
    PRIMARY KEY (slot_id, team)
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
