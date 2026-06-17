"""Projection: bracket parsing and group-finish probability estimation."""

from pathlib import Path

import pytest

from app.ingest import load_fixture
from app.models import Group, Standing
from app.projection import (
    group_finish_probabilities,
    parse_placeholder,
    project,
)

FIXTURE = Path(__file__).parent / "fixtures" / "worldcup_2026_sample.json"


@pytest.fixture
def data():
    return load_fixture(FIXTURE)


# --- Placeholder parsing ----------------------------------------------------


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Winner Group A", ("Group A", 1)),
        ("Runner-up Group B", ("Group B", 2)),
        ("Runners-up Group C", ("Group C", 2)),
        ("1A", ("Group A", 1)),
        ("2B", ("Group B", 2)),
        ("Winner of Group D", ("Group D", 1)),
        ("Winner Match 73", None),  # references a match, not a group
        ("", None),
        (None, None),
    ],
)
def test_parse_placeholder(text, expected):
    assert parse_placeholder(text) == expected


# --- Group-finish probabilities ---------------------------------------------


def _locked_group():
    # All matches played (each of 4 teams played 3) -> positions are final.
    return Group(
        name="Group X",
        standings=[
            Standing(team="A", played=3, won=3, points=9, goals_for=7, goals_against=1),
            Standing(team="B", played=3, won=2, points=6, goals_for=4, goals_against=2),
            Standing(team="C", played=3, won=1, points=3, goals_for=2, goals_against=4),
            Standing(team="D", played=3, points=0, goals_for=0, goals_against=6),
        ],
    )


def test_locked_group_is_deterministic():
    probs = group_finish_probabilities(_locked_group())
    assert probs["A"].p_first == 1.0
    assert probs["B"].p_second == 1.0
    assert probs["A"].p_second == 0.0
    assert probs["C"].p_first == 0.0


def _open_group():
    # Each of 4 teams has played 1 of 3 -> two matches still to come.
    return Group(
        name="Group Y",
        standings=[
            Standing(team="Lead", played=1, won=1, points=3, goals_for=3, goals_against=0),
            Standing(team="Mid1", played=1, drawn=1, points=1, goals_for=1, goals_against=1),
            Standing(team="Mid2", played=1, drawn=1, points=1, goals_for=1, goals_against=1),
            Standing(team="Low", played=1, lost=1, points=0, goals_for=0, goals_against=3),
        ],
    )


def test_open_group_probabilities_are_uncertain_and_ordered():
    probs = group_finish_probabilities(_open_group())
    # Leader is favored but far from certain with two games left.
    assert probs["Lead"].p_first == max(p.p_first for p in probs.values())
    assert 0.0 < probs["Lead"].p_first < 1.0
    assert probs["Lead"].p_first > probs["Low"].p_first


def test_probabilities_sum_to_one():
    probs = group_finish_probabilities(_open_group())
    assert abs(sum(p.p_first for p in probs.values()) - 1.0) < 1e-9
    assert abs(sum(p.p_second for p in probs.values()) - 1.0) < 1e-9


def test_empty_group_yields_no_probabilities():
    assert group_finish_probabilities(Group(name="Z")) == {}


# --- End-to-end projection on the fixture -----------------------------------


def test_project_resolves_knockout_slots(data):
    projections = {p.slot_id: p for p in project(data)}
    # The fixture's only knockout match is M73 (Round of 16), two slots.
    assert set(projections) == {"M73-home", "M73-away"}

    home = projections["M73-home"]  # "Winner Group A"
    assert home.group == "Group A"
    assert home.position == 1
    assert home.round == "Round of 16"
    assert home.projected_team == "Croatia"  # leads Group A on goal difference
    assert 0.0 < home.probability < 1.0
    assert home.venue is not None and home.venue.city == "Los Angeles"

    away = projections["M73-away"]  # "Runner-up Group B"
    assert away.group == "Group B"
    assert away.position == 2
    # Argentina dominates Group B while France and Japan (tied) split the
    # chasing pack, so Argentina is the single most likely team to finish 2nd
    # as well as 1st. argmax P(2nd) is therefore Argentina here.
    assert away.projected_team == "Argentina"
    assert 0.0 < away.probability < 1.0
