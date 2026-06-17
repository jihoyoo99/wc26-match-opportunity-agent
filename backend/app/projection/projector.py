"""Knockout-slot projection.

Physical knockout slots are fixed in the data; only which team fills each is
unknown. openfootball encodes the bracket as placeholder team names like
"Winner Group A" / "Runner-up Group B", so we:

1. Estimate each group's finishing probabilities from current standings, with
   confidence that grows as fewer matches remain (a transparent Plackett-Luce
   weighting — no Monte Carlo, no LLM).
2. Parse each knockout slot's placeholder to a (group, position) and read off
   the most likely team plus its probability.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from app.models import Group, SlotProjection, TournamentData


@dataclass(frozen=True)
class FinishProbabilities:
    """P(team finishes 1st) and P(team finishes 2nd) in its group."""

    p_first: float
    p_second: float


# Higher temperature = flatter (more uncertain) distribution. It scales with the
# average matches still to play, so a finished group is effectively locked in.
_TEMPERATURE_PER_REMAINING = 1.5

_GROUP_RE = re.compile(
    r"(winner|runners?[- ]?up|1st|2nd)\s+(?:of\s+)?group\s+([a-l])",
    re.IGNORECASE,
)
_SHORT_RE = re.compile(r"^\s*([12])\s*([a-l])\s*$", re.IGNORECASE)


def parse_placeholder(text: str | None) -> tuple[str, int] | None:
    """Map a bracket placeholder to (group_name, position). None if not a group slot."""
    if not text:
        return None
    m = _GROUP_RE.search(text)
    if m:
        word = m.group(1).lower()
        position = 1 if word.startswith("winner") or word == "1st" else 2
        return f"Group {m.group(2).upper()}", position
    m = _SHORT_RE.match(text)
    if m:
        return f"Group {m.group(2).upper()}", int(m.group(1))
    # Intentionally unhandled in v1, so the slot is left unprojected: best-third
    # placeholders like "3A/B/C/D/F" and match-fed ones like "W74"/"L101"
    # (Round of 16 -> Final). Both are deferred post-launch — projecting them
    # would over-promise on the roughest, most conditional odds. See
    # docs/data_source.md.
    return None


def group_finish_probabilities(group: Group) -> dict[str, FinishProbabilities]:
    """Estimate 1st/2nd-place probabilities for each team in a group."""
    standings = group.standings
    n = len(standings)
    if n == 0:
        return {}

    games_total = n - 1  # round-robin: each team plays every other once
    remaining = {s.team: max(0, games_total - s.played) for s in standings}
    avg_remaining = sum(remaining.values()) / n

    # Group is decided: positions follow the (already sorted) standings exactly.
    if avg_remaining == 0:
        return {
            s.team: FinishProbabilities(
                p_first=1.0 if i == 0 else 0.0,
                p_second=1.0 if i == 1 else 0.0,
            )
            for i, s in enumerate(standings)
        }

    # Strength: points first, goal difference and goals scored as faint tiebreaks.
    strength = {
        s.team: s.points + 0.1 * s.goal_difference + 0.001 * s.goals_for
        for s in standings
    }
    temperature = _TEMPERATURE_PER_REMAINING * avg_remaining
    weights = {team: math.exp(value / temperature) for team, value in strength.items()}
    total = sum(weights.values())

    p_first = {team: w / total for team, w in weights.items()}

    # Plackett-Luce: P(i is 2nd) = sum over possible 1st-place j of
    # P(j is 1st) * (i's share of the remaining field).
    p_second: dict[str, float] = {}
    for team in weights:
        acc = 0.0
        for other, first_prob in p_first.items():
            if other == team:
                continue
            denom = total - weights[other]
            if denom > 0:
                acc += first_prob * (weights[team] / denom)
        p_second[team] = acc

    return {
        team: FinishProbabilities(p_first=p_first[team], p_second=p_second[team])
        for team in weights
    }


def project(data: TournamentData) -> list[SlotProjection]:
    """Project the most likely team (and confidence) for each knockout slot."""
    group_probs = {g.name: group_finish_probabilities(g) for g in data.groups}
    group_order = {
        g.name: {s.team: i for i, s in enumerate(g.standings)} for g in data.groups
    }

    projections: list[SlotProjection] = []
    for match in data.matches:
        if match.group is not None:
            continue  # group-stage teams are already known, nothing to project
        for side, placeholder in (("home", match.home_team), ("away", match.away_team)):
            if not placeholder:
                continue
            projected_team: str | None = None
            probability = 0.0
            group_name: str | None = None
            position: int | None = None

            parsed = parse_placeholder(placeholder)
            if parsed:
                group_name, position = parsed
                probs = group_probs.get(group_name)
                if probs:
                    order = group_order.get(group_name, {})
                    field = "p_first" if position == 1 else "p_second"
                    # Highest probability wins; ties break toward the better
                    # current standing (lower order index).
                    team, finish = max(
                        probs.items(),
                        key=lambda kv: (getattr(kv[1], field), -order.get(kv[0], 999)),
                    )
                    projected_team = team
                    probability = getattr(finish, field)

            projections.append(
                SlotProjection(
                    slot_id=f"M{match.match_number}-{side}",
                    match_number=match.match_number,
                    round=match.round,
                    group=group_name,
                    position=position,
                    placeholder=placeholder,
                    projected_team=projected_team,
                    probability=probability,
                    date=match.date,
                    venue=match.venue,
                )
            )
    return projections
