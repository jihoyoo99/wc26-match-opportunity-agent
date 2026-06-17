"""History persistence: run snapshots, emailed digests, and the alert ledger.

A *snapshot* is the full ranked list from one run — recorded every run, so the
dashboard/demo can show the latest and "it ran, nothing new" is always
distinguishable from "it didn't run". A *digest* logs what was actually emailed.
``alerts_sent`` is the dedupe ledger, keyed per ``(slot_id, team)``: an
opportunity is "new" (worth emailing) only while it carries a team of interest
that hasn't been alerted for that slot yet. So a fresh team entering a slot's
candidate set re-alerts, while an unchanged slot stays quiet.
"""

from __future__ import annotations

import datetime
import json

from app.models import Opportunity, Preferences, Snapshot
from app.store.db import connect, init_db


def _card_teams(opp: Opportunity) -> list[str]:
    """The teams of interest a card is keyed on: its ``teams[]``, or the headline
    projected team as a fallback for a card that somehow carries neither."""
    teams = [t.team for t in opp.teams]
    if teams:
        return teams
    return [opp.projected_team] if opp.projected_team else []


class HistoryStore:
    """Persists snapshots, digests, and the alert ledger in SQLite."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        init_db(db_path)

    # --- Snapshots (full ranked list per run) -------------------------------

    def save_snapshot(self, snapshot: Snapshot) -> int:
        opportunities = json.dumps([o.model_dump(mode="json") for o in snapshot.opportunities])
        preferences = (
            json.dumps(snapshot.preferences.model_dump(mode="json"))
            if snapshot.preferences is not None
            else None
        )
        conn = connect(self.db_path)
        try:
            cur = conn.execute(
                "INSERT INTO snapshots (run_at, opportunities, preferences) VALUES (?, ?, ?)",
                (snapshot.run_at.isoformat(), opportunities, preferences),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            conn.close()

    def latest_snapshot(self) -> Snapshot | None:
        conn = connect(self.db_path)
        try:
            row = conn.execute(
                "SELECT run_at, opportunities, preferences FROM snapshots ORDER BY id DESC LIMIT 1"
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            return None
        opportunities = [Opportunity.model_validate(d) for d in json.loads(row["opportunities"])]
        preferences = (
            Preferences.model_validate(json.loads(row["preferences"]))
            if row["preferences"]
            else None
        )
        return Snapshot(
            run_at=datetime.datetime.fromisoformat(row["run_at"]),
            opportunities=opportunities,
            preferences=preferences,
        )

    # --- Emitted digests (audit log) ----------------------------------------

    def save_digest(
        self,
        run_at: datetime.datetime,
        *,
        subject: str,
        text: str,
        html: str,
        opportunity_count: int,
    ) -> None:
        conn = connect(self.db_path)
        try:
            conn.execute(
                "INSERT INTO digests (run_at, subject, text, html, opportunity_count) "
                "VALUES (?, ?, ?, ?, ?)",
                (run_at.isoformat(), subject, text, html, opportunity_count),
            )
            conn.commit()
        finally:
            conn.close()

    # --- Dedupe ledger ------------------------------------------------------

    def already_alerted(self) -> set[tuple[str, str]]:
        conn = connect(self.db_path)
        try:
            rows = conn.execute("SELECT slot_id, team FROM alerts_sent").fetchall()
        finally:
            conn.close()
        return {(r["slot_id"], r["team"]) for r in rows}

    def new_opportunities(self, opportunities: list[Opportunity]) -> list[Opportunity]:
        """The opportunities worth emailing: those carrying at least one
        (slot_id, team) pair not yet in the ledger."""
        seen = self.already_alerted()
        return [
            opp
            for opp in opportunities
            if any((opp.slot_id, team) not in seen for team in _card_teams(opp))
        ]

    def record_alerts(self, opportunities: list[Opportunity], run_at: datetime.datetime) -> None:
        """Record every (slot_id, team) pair for the given (just-emailed) cards.
        Idempotent: re-recording a pair keeps its original first_sent_at."""
        now = run_at.isoformat()
        pairs = {(opp.slot_id, team) for opp in opportunities for team in _card_teams(opp)}
        if not pairs:
            return
        conn = connect(self.db_path)
        try:
            conn.executemany(
                "INSERT OR IGNORE INTO alerts_sent (slot_id, team, first_sent_at) "
                "VALUES (?, ?, ?)",
                [(slot_id, team, now) for slot_id, team in pairs],
            )
            conn.commit()
        finally:
            conn.close()
