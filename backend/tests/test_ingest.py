"""Ingestion normalizes openfootball data and derives standings correctly."""

from datetime import date
from pathlib import Path

import pytest

from app.ingest import load_fixture, normalize

FIXTURE = Path(__file__).parent / "fixtures" / "worldcup_2026_sample.json"


@pytest.fixture
def data():
    return load_fixture(FIXTURE)


def _by_num(data):
    return {m.match_number: m for m in data.matches}


# --- Normalization ----------------------------------------------------------


def test_counts_matches_and_groups(data):
    assert len(data.matches) == 9
    assert {g.name for g in data.groups} == {"Group A", "Group B"}


def test_parses_a_played_match_with_venue(data):
    m = _by_num(data)[1]
    assert m.home_team == "Mexico"
    assert m.away_team == "Brazil"
    assert m.group == "Group A"
    assert m.date == date(2026, 6, 11)
    assert m.venue is not None
    assert m.venue.city == "Mexico City"
    assert m.venue.name == "Estadio Azteca"


def test_missing_venue_degrades_to_none(data):
    # Match 2 has no city/stadium/country fields.
    assert _by_num(data)[2].venue is None


def test_knockout_match_has_no_group(data):
    m = _by_num(data)[73]
    assert m.round == "Round of 16"
    assert m.group is None
    assert m.venue is not None
    assert m.venue.city == "Los Angeles"


# --- Derived standings (the non-trivial logic) ------------------------------


def _group(data, name):
    return next(g for g in data.groups if g.name == name)


def test_group_a_standings_order_with_tiebreak(data):
    # Croatia and Brazil both finish on 4 pts; Croatia is ahead on goal diff.
    order = [s.team for s in _group(data, "Group A").standings]
    assert order == ["Croatia", "Brazil", "Mexico", "Cameroon"]


def test_group_a_points_and_goal_difference(data):
    standings = {s.team: s for s in _group(data, "Group A").standings}

    croatia = standings["Croatia"]
    assert (croatia.points, croatia.goal_difference, croatia.played) == (4, 3, 2)

    brazil = standings["Brazil"]
    assert (brazil.points, brazil.goal_difference) == (4, 1)

    mexico = standings["Mexico"]
    assert (mexico.points, mexico.won, mexico.drawn, mexico.lost) == (1, 0, 1, 1)

    cameroon = standings["Cameroon"]
    assert (cameroon.goals_for, cameroon.goals_against) == (0, 3)


def test_unplayed_matches_do_not_affect_standings(data):
    # Group A has 6 scheduled matches but only 4 are played; every team has
    # played exactly 2.
    assert all(s.played == 2 for s in _group(data, "Group A").standings)


# --- normalize() on minimal input -------------------------------------------


def test_normalize_handles_empty_and_unnumbered():
    result = normalize({"rounds": [{"name": "X", "matches": [{"team1": "A", "team2": "B"}]}]})
    # The match has no "num", so it is skipped; no groups form.
    assert result.matches == []
    assert result.groups == []
