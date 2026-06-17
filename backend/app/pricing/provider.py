"""Price provider.

``PriceProvider`` is the swappable interface. ``EstimatedPriceProvider`` is the
v1 default: it anchors on FIFA face value (by stage and category) and estimates
a resale price as ``face_value x premium``, where the premium is a transparent
multiplier built from stage, matchup appeal, days-to-match, and slot
probability. Every output is flagged ``is_estimate=True``. A future
``LivePriceProvider`` can implement the same interface against a real feed.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import yaml
from pydantic import BaseModel

from app.models import Match
from app.scoring import stage_weight_for, team_strength

_DEFAULT_FACE_VALUES = Path(__file__).parent / "face_values.yaml"

# Group matches involving these (or a top-tier team) use the marquee face-value
# row, which is much higher than the non-host group row.
_HOST_NATIONS = {"United States", "Canada", "Mexico"}
_MARQUEE_STRENGTH = 1.0

# Premium = 1 + weighted factors. Coefficients are tunable; the formula is the
# tested contract. Floor of 1.0 (we don't estimate resale below face here).
_STAGE_COEF = 0.8
_APPEAL_COEF = 0.7
_SCARCITY_COEF = 0.4
_CERTAINTY_COEF = 0.3
_SCARCITY_HORIZON_DAYS = 30


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class PriceContext(BaseModel):
    """Inputs (beyond the match itself) that shape the estimated price."""

    matchup_appeal: float = 0.5
    slot_probability: float = 1.0
    days_to_match: int | None = None


class PriceEstimate(BaseModel):
    # Face value spans the seat categories (Cat 4 cheapest -> Cat 1 priciest);
    # the same premium multiplier applies across the range.
    face_value_low: float
    face_value_high: float
    estimated_price_low: float  # face_value_low x premium
    estimated_price_high: float  # face_value_high x premium
    premium: float
    currency: str
    is_estimate: bool = True


class PriceProvider(ABC):
    """Swappable pricing interface."""

    @abstractmethod
    def get_anchor(self, match: Match, category: str = "cat1") -> float: ...

    @abstractmethod
    def get_estimated_price(self, match: Match, context: PriceContext) -> PriceEstimate: ...


def _is_marquee_group(match: Match) -> bool:
    if match.group is None:
        return False
    teams = [t for t in (match.home_team, match.away_team) if t]
    return any(t in _HOST_NATIONS or team_strength(t) >= _MARQUEE_STRENGTH for t in teams)


def _stage_key(round_name: str, marquee_group: bool) -> str:
    r = (round_name or "").lower()
    if "32" in r:
        return "round_of_32"
    if "16" in r:
        return "round_of_16"
    if "quarter" in r:
        return "quarterfinal"
    if "semi" in r:
        return "semifinal"
    if "third" in r:
        return "third_place"
    if "final" in r:
        return "final"
    return "group_marquee" if marquee_group else "group"


def _scarcity(days_to_match: int | None) -> float:
    """1.0 when the match is imminent, fading to 0 by the scarcity horizon."""
    if days_to_match is None:
        return 0.0
    return _clamp(1.0 - days_to_match / _SCARCITY_HORIZON_DAYS)


def _premium(
    stage_weight: float,
    matchup_appeal: float,
    days_to_match: int | None,
    slot_probability: float,
) -> float:
    return (
        1.0
        + _STAGE_COEF * _clamp(stage_weight)
        + _APPEAL_COEF * _clamp(matchup_appeal)
        + _SCARCITY_COEF * _scarcity(days_to_match)
        + _CERTAINTY_COEF * _clamp(slot_probability)
    )


class EstimatedPriceProvider(PriceProvider):
    """Face value x transparent premium. Always labels output as an estimate."""

    def __init__(self, face_values_path: str | Path = _DEFAULT_FACE_VALUES) -> None:
        with open(face_values_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        self._currency: str = data.get("currency", "USD")
        self._stages: dict[str, dict[str, float]] = data.get("stages", {})

    def get_anchor(self, match: Match, category: str = "cat1") -> float:
        stage = _stage_key(match.round, _is_marquee_group(match))
        table = self._stages.get(stage, {})
        # Fall back to cat1 if the requested category is missing.
        return float(table.get(category, table.get("cat1", 0.0)))

    def get_estimated_price(self, match: Match, context: PriceContext) -> PriceEstimate:
        stage = _stage_key(match.round, _is_marquee_group(match))
        faces = [float(v) for v in self._stages.get(stage, {}).values()]
        if not faces:
            faces = [self.get_anchor(match)]
        face_low, face_high = min(faces), max(faces)
        premium = _premium(
            stage_weight=stage_weight_for(match.round),
            matchup_appeal=context.matchup_appeal,
            days_to_match=context.days_to_match,
            slot_probability=context.slot_probability,
        )
        return PriceEstimate(
            face_value_low=face_low,
            face_value_high=face_high,
            estimated_price_low=round(face_low * premium, 2),
            estimated_price_high=round(face_high * premium, 2),
            premium=premium,
            currency=self._currency,
            is_estimate=True,
        )
