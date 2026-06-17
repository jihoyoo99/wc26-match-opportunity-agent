"""Scoring.

Pure function combining matchup appeal, stage weight, price-vs-anchor ratio,
and slot probability, weighted by the user's matchup-vs-price preference. No
geographic term in v1. Output: 0-100 score + component breakdown.
"""

from app.scoring.scorer import (
    ScoreBreakdown,
    matchup_appeal_for,
    score,
    stage_weight_for,
    team_strength,
)

__all__ = [
    "ScoreBreakdown",
    "matchup_appeal_for",
    "score",
    "stage_weight_for",
    "team_strength",
]
