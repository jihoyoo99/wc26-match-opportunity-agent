"""The live (flat ``matches[]``) openfootball schema normalizes correctly.

Runs against a recorded real snapshot pinned to a source SHA, so it's offline
and deterministic. This is the regression guard for the South Korea bug: real
teams must appear in the normalized data.
"""

from pathlib import Path

import pytest

from app.ingest import load_fixture

LIVE = Path(__file__).parent / "fixtures" / "openfootball_2026_live.json"


@pytest.fixture
def data():
    return load_fixture(LIVE)


def _group(data, name):
    return next(g for g in data.groups if g.name == name)


def test_counts_groups_and_match_split(data):
    assert len(data.matches) == 104
    assert len(data.groups) == 12
    assert sum(1 for m in data.matches if m.group) == 72
    assert sum(1 for m in data.matches if not m.group) == 32


def test_positional_match_numbers(data):
    by_num = {m.match_number: m for m in data.matches}
    assert min(by_num) == 1 and max(by_num) == 104
    # Round of 32 occupies 73-88 under positional numbering — the scheme the
    # knockout W<n>/L<n> references rely on.
    r32 = sorted(m.match_number for m in data.matches if m.round == "Round of 32")
    assert r32 == list(range(73, 89))


def test_south_korea_appears(data):
    # The whole point of step 8.5: a real team that the old sample lacked.
    teams = {s.team for s in _group(data, "Group A").standings}
    assert "South Korea" in teams


def test_group_a_standings_derived_from_real_results(data):
    # Mexico 2-0 South Africa and South Korea 2-1 Czech Republic: Mexico and
    # South Korea both on 3 pts, Mexico ahead on goal difference.
    standings = _group(data, "Group A").standings
    assert [s.team for s in standings][:2] == ["Mexico", "South Korea"]
    sk = next(s for s in standings if s.team == "South Korea")
    assert (sk.points, sk.won, sk.goal_difference) == (3, 1, 1)


def test_ground_maps_to_venue_city(data):
    by_num = {m.match_number: m for m in data.matches}
    m = by_num[73]  # first Round of 32 match
    assert m.round == "Round of 32"
    assert m.group is None
    assert m.venue is not None
    assert m.venue.city == "Los Angeles (Inglewood)"
