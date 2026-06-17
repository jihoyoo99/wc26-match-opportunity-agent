"""Opportunity scoring.

A pure function: the same inputs always produce the same 0-100 score plus a
component breakdown. It blends how *appealing* a match is (matchup quality +
stage) against how good its *value* is (estimated price vs face anchor),
tilted by the user's matchup-vs-price preference, then scales the whole thing
by how likely the projected team is to actually be there. No geographic term
in v1; no LLM.
"""

from __future__ import annotations

from pydantic import BaseModel

# Rough, transparent desirability of each nation as a draw (0..1). Anything not
# listed (including knockout placeholders like "Winner Group A") defaults to
# the midpoint, so an unknown opponent is treated as average rather than zero.
_DEFAULT_STRENGTH = 0.5
_NATION_STRENGTH: dict[str, float] = {
    "Brazil": 1.0, "Argentina": 1.0, "France": 1.0, "Spain": 1.0,
    "Germany": 1.0, "England": 1.0,
    "Portugal": 0.8, "Netherlands": 0.8, "Italy": 0.8, "Belgium": 0.8,
    "Croatia": 0.8, "Uruguay": 0.8,
    "Mexico": 0.6, "United States": 0.6, "Japan": 0.6, "Morocco": 0.6,
    "Senegal": 0.6, "Denmark": 0.6, "Switzerland": 0.6, "Colombia": 0.6,
}


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def team_strength(team: str | None) -> float:
    """0..1 draw/strength of a single nation; unknown teams get the midpoint."""
    return _NATION_STRENGTH.get(team or "", _DEFAULT_STRENGTH)


def matchup_appeal_for(home: str | None, away: str | None) -> float:
    """0..1 appeal of a pairing, the average draw of the two teams."""
    return (team_strength(home) + team_strength(away)) / 2.0


def stage_weight_for(round_name: str) -> float:
    """0..1 weight for how big the stage is. Later rounds matter more."""
    r = (round_name or "").lower()
    if "semi" in r:
        return 0.9
    if "quarter" in r:
        return 0.8
    if "round of 16" in r or "16" in r:
        return 0.65
    if "round of 32" in r or "32" in r:
        return 0.55
    if "final" in r:
        return 1.0
    return 0.4  # group stage / matchdays


class ScoreBreakdown(BaseModel):
    """The score plus every component that produced it, for transparency."""

    matchup_appeal: float
    stage_weight: float
    appeal_score: float
    price_vs_anchor: float
    value_score: float
    slot_probability: float
    matchup_vs_price_weight: float
    desirability: float
    score: float  # 0..100


def score(
    *,
    matchup_appeal: float,
    stage_weight: float,
    price_vs_anchor: float,
    slot_probability: float,
    matchup_vs_price_weight: float,
) -> ScoreBreakdown:
    """Combine the components into a 0-100 score with a full breakdown.

    - appeal_score: how attractive the match is (matchup quality + stage).
    - value_score: 1.0 at/below face value, falling to 0 at 2x face.
    - desirability: appeal vs value, tilted by the user's preference weight.
    - score: desirability scaled by slot probability, on a 0-100 scale.
    """
    weight = _clamp(matchup_vs_price_weight)
    appeal_score = 0.6 * _clamp(matchup_appeal) + 0.4 * _clamp(stage_weight)
    value_score = _clamp(2.0 - price_vs_anchor)
    desirability = weight * appeal_score + (1.0 - weight) * value_score
    final = 100.0 * desirability * _clamp(slot_probability)

    return ScoreBreakdown(
        matchup_appeal=matchup_appeal,
        stage_weight=stage_weight,
        appeal_score=appeal_score,
        price_vs_anchor=price_vs_anchor,
        value_score=value_score,
        slot_probability=slot_probability,
        matchup_vs_price_weight=weight,
        desirability=desirability,
        score=final,
    )
