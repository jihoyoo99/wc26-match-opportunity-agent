"""The core domain models construct, validate, and serialize as expected."""

from datetime import datetime

from app.models import Opportunity, Preferences, Snapshot, Standing


def test_preferences_defaults():
    p = Preferences()
    assert p.teams == []
    assert p.max_price is None
    assert p.matchup_vs_price_weight == 0.5


def test_standing_goal_difference():
    s = Standing(team="Brazil", goals_for=5, goals_against=2)
    assert s.goal_difference == 3


def test_snapshot_round_trips_to_json():
    opp = Opportunity(
        slot_id="M73",
        match_label="Round of 16 — Slot A",
        round="Round of 16",
        venue="MetLife Stadium",
        city="East Rutherford",
        country="USA",
    )
    snap = Snapshot(run_at=datetime(2026, 6, 17, 12, 0, 0), opportunities=[opp])
    assert snap.opportunities[0].slot_id == "M73"
    # The API will serialize snapshots to JSON, so confirm that path works.
    assert "M73" in snap.model_dump_json()
