"""Daily-path persistence + dedupe: a snapshot every run, email only what's new."""

from datetime import date
from pathlib import Path

import pytest

from app.agent import run_daily
from app.ingest import load_fixture
from app.models import Preferences
from app.store import HistoryStore
from app.store.db import connect

FIXTURE = Path(__file__).parent / "fixtures" / "worldcup_2026_sample.json"
TODAY = date(2026, 6, 17)


@pytest.fixture
def tournament():
    return load_fixture(FIXTURE)


class _RecordingNotifier:
    def __init__(self):
        self.sent = []

    def send(self, subject, html, text, to):
        self.sent.append({"subject": subject, "text": text, "to": to})


def _run(db, prefs, notifier, tournament):
    return run_daily(
        prefs,
        tournament=tournament,
        today=TODAY,
        notifier=notifier,
        recipient=prefs.email,
        db_path=db,
    )


def _count(db, table):
    conn = connect(db)
    try:
        return conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]
    finally:
        conn.close()


def test_first_run_records_snapshot_emails_and_logs_digest(tmp_path, tournament):
    db = str(tmp_path / "h.db")
    notifier = _RecordingNotifier()
    result = _run(db, Preferences(teams=["Brazil"], email="fan@test.com"), notifier, tournament)

    assert result["sent"] is True
    assert len(notifier.sent) == 1
    store = HistoryStore(db)
    assert store.latest_snapshot() is not None
    assert store.already_alerted()  # ledger populated
    assert _count(db, "digests") == 1


def test_identical_second_run_records_snapshot_but_emails_nothing(tmp_path, tournament):
    db = str(tmp_path / "h.db")
    prefs = Preferences(teams=["Brazil"], email="fan@test.com")

    _run(db, prefs, _RecordingNotifier(), tournament)  # run 1 emails everything
    second = _RecordingNotifier()
    result = _run(db, prefs, second, tournament)  # run 2: nothing new

    assert result["sent"] is False
    assert second.sent == []
    # ...but the run is still on record: a second snapshot was written, so
    # "it ran, nothing new" stays distinguishable from "it didn't run".
    assert _count(db, "snapshots") == 2
    assert _count(db, "digests") == 1  # no new digest logged for a no-email run


def test_new_team_entering_a_slot_re_alerts(tmp_path, tournament):
    db = str(tmp_path / "h.db")
    _run(db, Preferences(teams=["Brazil"], email="fan@test.com"), _RecordingNotifier(), tournament)

    # Croatia (also Group A) is now followed, entering the shared Group-A
    # knockout slots' candidate sets — so those cards are new again.
    notifier = _RecordingNotifier()
    result = _run(
        db, Preferences(teams=["Brazil", "Croatia"], email="fan@test.com"), notifier, tournament
    )

    assert result["sent"] is True
    assert "Croatia" in notifier.sent[0]["text"]
