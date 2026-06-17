"""Projection against the live bracket grammar.

v1 projects group matches + Round-of-32 winner/runner-up slots (1X/2X). It
deliberately does NOT project best-third (3A/B/C/D/F) or match-fed (W<n>/L<n>,
Round of 16 -> Final) slots. These tests lock that scope in against the recorded
real fixture — and double as the end-to-end regression guard for the South Korea
bug.
"""

from datetime import date
from pathlib import Path

import pytest

from app.agent import run_preview
from app.ingest import load_fixture
from app.models import Preferences
from app.projection import parse_placeholder
from app.projection import project as project_slots

LIVE = Path(__file__).parent / "fixtures" / "openfootball_2026_live.json"


@pytest.fixture
def data():
    return load_fixture(LIVE)


def test_parse_handles_live_group_forms_and_defers_the_rest():
    assert parse_placeholder("1A") == ("Group A", 1)
    assert parse_placeholder("2B") == ("Group B", 2)
    # Deferred placeholders must parse to None so the slot is left unprojected.
    assert parse_placeholder("3A/B/C/D/F") is None
    assert parse_placeholder("W74") is None
    assert parse_placeholder("L101") is None


def test_project_fills_group_fed_slots_and_skips_deferred(data):
    projections = project_slots(data)
    for p in projections:
        placeholder = p.placeholder or ""
        if placeholder[:1] in ("3", "W", "L"):
            assert p.projected_team is None, f"{placeholder} should be unprojected"
    # The clean 1X/2X (Round of 32) slots do get projected teams.
    group_fed = [
        p
        for p in projections
        if len(p.placeholder or "") == 2 and (p.placeholder or "")[:1] in ("1", "2")
    ]
    assert group_fed and any(p.projected_team for p in group_fed)


def test_south_korea_returns_real_opportunities(data):
    # The victory condition, at the data+projection level: a real team the old
    # sample never had now yields group matches + a Round-of-32 slot, and never
    # a deeper round.
    ops = run_preview(Preferences(teams=["South Korea"]), tournament=data, today=date(2026, 6, 17))
    assert ops, "South Korea should return opportunities from live data"

    rounds = {o.round for o in ops}
    assert any(r.startswith("Matchday") for r in rounds)  # confirmed group games
    assert "Round of 32" in rounds  # a projected first-knockout slot
    deeper = {"Round of 16", "Quarter-final", "Semi-final", "Match for third place", "Final"}
    assert rounds.isdisjoint(deeper), f"v1 must not project deeper rounds: {rounds & deeper}"

    # Every surfaced opportunity actually involves South Korea.
    assert all(
        o.projected_team == "South Korea" or any(t.team == "South Korea" for t in o.teams)
        for o in ops
    )
