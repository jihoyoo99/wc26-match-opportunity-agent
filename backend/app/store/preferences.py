"""Read and write the user's preferences.

This is a single-user, self-hosted app, so there is exactly one preferences
record. We pin it to ``id = 1`` and ``save`` performs an "upsert" (insert the
row the first time, update it every time after), so saving twice never creates
a second row.
"""

from __future__ import annotations

import datetime
import json

from app.models import Preferences
from app.store.db import connect, init_db


class PreferenceStore:
    """Persists a single :class:`Preferences` record in SQLite."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        init_db(db_path)

    def save(self, prefs: Preferences) -> None:
        conn = connect(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO preferences
                    (id, teams, max_price, matchup_vs_price_weight,
                     email, raw_text, updated_at)
                VALUES (1, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    teams                   = excluded.teams,
                    max_price               = excluded.max_price,
                    matchup_vs_price_weight = excluded.matchup_vs_price_weight,
                    email                   = excluded.email,
                    raw_text                = excluded.raw_text,
                    updated_at              = excluded.updated_at
                """,
                (
                    json.dumps(prefs.teams),
                    prefs.max_price,
                    prefs.matchup_vs_price_weight,
                    prefs.email,
                    prefs.raw_text,
                    datetime.datetime.now(datetime.UTC).isoformat(),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def load(self) -> Preferences:
        """Return the saved preferences, or sensible defaults if none exist."""
        conn = connect(self.db_path)
        try:
            row = conn.execute(
                "SELECT teams, max_price, matchup_vs_price_weight, email, raw_text "
                "FROM preferences WHERE id = 1"
            ).fetchone()
        finally:
            conn.close()

        if row is None:
            return Preferences()
        return Preferences(
            teams=json.loads(row["teams"]),
            max_price=row["max_price"],
            matchup_vs_price_weight=row["matchup_vs_price_weight"],
            email=row["email"],
            raw_text=row["raw_text"],
        )
