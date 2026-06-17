"""HistoryStore: snapshot round-trips, digest logging, and the dedupe ledger."""

import datetime
from datetime import date

import pytest

from app.models import Opportunity, OpportunityTeam, Preferences, Snapshot
from app.store import HistoryStore
from app.store.db import connect

RUN_AT = datetime.datetime(2026, 6, 17, 8, 0, 0)


def _opp(slot_id, teams, *, round_="Round of 32", date_=None, score=50.0):
    return Opportunity(
        slot_id=slot_id,
        match_label=f"{slot_id} match",
        round=round_,
        venue="",
        city="",
        country="",
        teams=[OpportunityTeam(team=t, probability=0.5) for t in teams],
        projected_team=teams[0] if teams else None,
        date=date_,
        score=score,
    )


@pytest.fixture
def store(tmp_path):
    return HistoryStore(str(tmp_path / "hist.db"))


# --- Snapshots --------------------------------------------------------------


def test_latest_snapshot_is_none_when_empty(store):
    assert store.latest_snapshot() is None


def test_snapshot_round_trip(store):
    snap = Snapshot(
        run_at=RUN_AT,
        opportunities=[
            _opp("M73", ["Brazil"], date_=date(2026, 6, 30), score=92.0),
            _opp("M9", ["South Korea", "Mexico"]),
        ],
    )
    store.save_snapshot(snap)

    got = store.latest_snapshot()
    assert got is not None
    assert got.run_at == RUN_AT
    assert [o.slot_id for o in got.opportunities] == ["M73", "M9"]
    assert got.opportunities[0].date == date(2026, 6, 30)
    assert got.opportunities[0].score == 92.0
    assert [t.team for t in got.opportunities[1].teams] == ["South Korea", "Mexico"]


def test_snapshot_round_trips_preferences(store):
    store.save_snapshot(
        Snapshot(
            run_at=RUN_AT,
            preferences=Preferences(teams=["Brazil"], max_price=400, email="a@b.com"),
            opportunities=[_opp("M1", ["Brazil"])],
        )
    )
    got = store.latest_snapshot()
    assert got.preferences is not None
    assert got.preferences.teams == ["Brazil"]
    assert got.preferences.max_price == 400
    assert got.preferences.email == "a@b.com"


def test_latest_returns_the_most_recent(store):
    store.save_snapshot(Snapshot(run_at=RUN_AT, opportunities=[_opp("M1", ["A"])]))
    later = RUN_AT + datetime.timedelta(days=1)
    store.save_snapshot(Snapshot(run_at=later, opportunities=[_opp("M2", ["B"])]))
    got = store.latest_snapshot()
    assert got.run_at == later
    assert [o.slot_id for o in got.opportunities] == ["M2"]


# --- Digest log -------------------------------------------------------------


def test_save_digest_logs_a_row(store):
    store.save_digest(RUN_AT, subject="s", text="t", html="<p>h</p>", opportunity_count=3)
    conn = connect(store.db_path)
    try:
        row = conn.execute("SELECT subject, opportunity_count FROM digests").fetchone()
    finally:
        conn.close()
    assert row["subject"] == "s"
    assert row["opportunity_count"] == 3


# --- Dedupe ledger ----------------------------------------------------------


def test_record_and_already_alerted_keys_per_slot_team(store):
    store.record_alerts([_opp("M73", ["Brazil", "Croatia"])], RUN_AT)
    assert store.already_alerted() == {("M73", "Brazil"), ("M73", "Croatia")}


def test_new_opportunities_filters_out_already_alerted(store):
    brazil = _opp("M73", ["Brazil"])
    korea = _opp("M9", ["South Korea"])
    store.record_alerts([brazil], RUN_AT)
    new = store.new_opportunities([brazil, korea])
    assert [o.slot_id for o in new] == ["M9"]


def test_new_team_entering_a_slot_re_alerts_then_goes_quiet(store):
    # Day 1: slot M73 alerted with only Brazil.
    store.record_alerts([_opp("M73", ["Brazil"])], RUN_AT)
    # Day 2: Croatia now also a candidate for the same slot -> the card is new.
    day2 = _opp("M73", ["Brazil", "Croatia"])
    assert store.new_opportunities([day2]) == [day2]
    # Once recorded, an unchanged slot is quiet on later runs.
    store.record_alerts([day2], RUN_AT)
    assert store.new_opportunities([day2]) == []


def test_record_alerts_is_idempotent(store):
    opp = _opp("M73", ["Brazil"])
    store.record_alerts([opp], RUN_AT)
    store.record_alerts([opp], RUN_AT + datetime.timedelta(days=1))
    assert store.already_alerted() == {("M73", "Brazil")}
