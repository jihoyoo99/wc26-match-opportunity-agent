"""Scoring is a pure function: known components -> known score."""

import pytest

from app.scoring import matchup_appeal_for, score, stage_weight_for

# --- Helper inputs ----------------------------------------------------------


def test_matchup_appeal_averages_team_strength():
    assert matchup_appeal_for("Brazil", "Argentina") == 1.0
    assert matchup_appeal_for("Mexico", "Japan") == pytest.approx(0.6)
    # Unknown teams / knockout placeholders default to the midpoint.
    assert matchup_appeal_for("Winner Group A", "Some Team") == 0.5


@pytest.mark.parametrize(
    "round_name,expected",
    [
        ("Final", 1.0),
        ("Semi-finals", 0.9),
        ("Quarter-finals", 0.8),
        ("Round of 16", 0.65),
        ("Round of 32", 0.55),
        ("Matchday 1", 0.4),
        ("", 0.4),
    ],
)
def test_stage_weight(round_name, expected):
    assert stage_weight_for(round_name) == expected


# --- Core scoring -----------------------------------------------------------


def test_known_components_give_known_score():
    b = score(
        matchup_appeal=0.8,
        stage_weight=0.65,
        price_vs_anchor=1.2,
        slot_probability=1.0,
        matchup_vs_price_weight=0.5,
    )
    # appeal = 0.6*0.8 + 0.4*0.65 = 0.74
    # value  = clamp(2 - 1.2)     = 0.8
    # desire = 0.5*0.74 + 0.5*0.8 = 0.77
    # score  = 100 * 0.77 * 1.0   = 77.0
    assert b.appeal_score == pytest.approx(0.74)
    assert b.value_score == pytest.approx(0.8)
    assert b.desirability == pytest.approx(0.77)
    assert b.score == pytest.approx(77.0)


def test_value_score_caps_and_floors():
    at_face = score(
        matchup_appeal=0, stage_weight=0, price_vs_anchor=1.0,
        slot_probability=1.0, matchup_vs_price_weight=0.0,
    )
    assert at_face.value_score == pytest.approx(1.0)

    below_face = score(
        matchup_appeal=0, stage_weight=0, price_vs_anchor=0.7,
        slot_probability=1.0, matchup_vs_price_weight=0.0,
    )
    assert below_face.value_score == pytest.approx(1.0)  # clamped at 1.0

    double_face = score(
        matchup_appeal=0, stage_weight=0, price_vs_anchor=2.0,
        slot_probability=1.0, matchup_vs_price_weight=0.0,
    )
    assert double_face.value_score == pytest.approx(0.0)  # clamped at 0.0


def test_weight_tilts_between_appeal_and_value():
    common = dict(matchup_appeal=1.0, stage_weight=1.0, price_vs_anchor=2.0, slot_probability=1.0)
    all_matchup = score(**common, matchup_vs_price_weight=1.0)
    all_price = score(**common, matchup_vs_price_weight=0.0)
    # appeal_score = 1.0, value_score = 0.0 here
    assert all_matchup.desirability == pytest.approx(1.0)
    assert all_price.desirability == pytest.approx(0.0)


def test_slot_probability_scales_the_score():
    common = dict(
        matchup_appeal=0.8, stage_weight=0.65,
        price_vs_anchor=1.2, matchup_vs_price_weight=0.5,
    )
    certain = score(**common, slot_probability=1.0)
    half = score(**common, slot_probability=0.5)
    assert half.score == pytest.approx(certain.score / 2.0)


def test_score_stays_within_bounds():
    best = score(
        matchup_appeal=1.0, stage_weight=1.0, price_vs_anchor=0.5,
        slot_probability=1.0, matchup_vs_price_weight=0.5,
    )
    worst = score(
        matchup_appeal=0.0, stage_weight=0.0, price_vs_anchor=3.0,
        slot_probability=0.0, matchup_vs_price_weight=0.5,
    )
    assert 0.0 <= worst.score <= best.score <= 100.0
