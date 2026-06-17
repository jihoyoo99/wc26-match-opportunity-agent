"""The agent produces team-centric, ranked, filtered opportunities."""

from datetime import date
from pathlib import Path

import pytest

from app.agent import run_preview
from app.ingest import load_fixture
from app.models import Preferences

FIXTURE = Path(__file__).parent / "fixtures" / "worldcup_2026_sample.json"
TODAY = date(2026, 6, 17)


@pytest.fixture
def tournament():
    return load_fixture(FIXTURE)


def _run(tournament, **prefs):
    return run_preview(Preferences(**prefs), tournament=tournament, today=TODAY)


def test_surfaces_brazil_group_and_knockout_slots(tournament):
    opps = _run(tournament, teams=["Brazil"])
    assert opps  # non-empty
    assert all(o.projected_team == "Brazil" for o in opps)
    slot_ids = {o.slot_id for o in opps}
    assert "M5-home" in slot_ids   # upcoming group game Brazil vs Cameroon
    assert "M73-home" in slot_ids  # Round of 16, "Winner Group A"


def test_results_are_sorted_by_score_descending(tournament):
    opps = _run(tournament, teams=["Brazil"])
    scores = [o.score for o in opps]
    assert scores == sorted(scores, reverse=True)


def test_group_opportunity_is_certain_knockout_is_not(tournament):
    opps = {o.slot_id: o for o in _run(tournament, teams=["Brazil"])}
    assert opps["M5-home"].probability == 1.0
    assert 0.0 < opps["M73-home"].probability < 1.0


def test_played_group_matches_are_excluded(tournament):
    # Brazil's MD1 (M1) and MD2 (M3) games are played; only the unplayed M5 shows.
    group_slots = {o.slot_id for o in _run(tournament, teams=["Brazil"]) if o.probability == 1.0}
    assert group_slots == {"M5-home"}


def test_case_insensitive_team_match(tournament):
    assert _run(tournament, teams=["brazil"])  # lowercase still matches "Brazil"


def test_max_price_filters_out_everything_cheap(tournament):
    assert _run(tournament, teams=["Brazil"], max_price=1.0) == []


def test_high_max_price_keeps_opportunities(tournament):
    assert len(_run(tournament, teams=["Brazil"], max_price=100_000.0)) >= 1


def test_no_teams_yields_no_opportunities(tournament):
    assert _run(tournament, teams=[]) == []


def test_opportunity_carries_price_and_reason(tournament):
    opp = next(o for o in _run(tournament, teams=["Brazil"]) if o.slot_id == "M73-home")
    assert opp.face_value > 0
    assert opp.estimated_price > 0
    assert opp.is_estimate is True
    assert opp.reason
    assert opp.link.startswith("https://")
    assert opp.round == "Round of 16"
