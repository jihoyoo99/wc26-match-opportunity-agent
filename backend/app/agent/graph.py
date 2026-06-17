"""The LangGraph agent.

Nodes run in order: load_prefs -> ingest -> project -> price -> score. The
spec's compose -> persist -> notify nodes are added in later chunks and are
skipped on the Preview path, so Preview ends after scoring and returns ranked
opportunities (with a plain templated reason; the LLM-written reason is the
digest step).

Opportunities are team-centric: for each of the user's teams we surface the
upcoming matches it could play in — group games it's already in (certain), and
knockout slots its group feeds (with that team's own finish probability).
"""

from __future__ import annotations

import pathlib
from dataclasses import dataclass
from datetime import date
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.ingest import load_fixture
from app.models import Match, Opportunity, Preferences, TournamentData
from app.pricing import EstimatedPriceProvider, PriceContext, PriceEstimate
from app.projection import (
    FinishProbabilities,
    group_finish_probabilities,
    parse_placeholder,
)
from app.projection import project as project_slots
from app.scoring import matchup_appeal_for, stage_weight_for, team_strength
from app.scoring import score as score_fn

_MAX_OPPORTUNITIES = 10
# When the user names no teams, default to this many top-ranked nations.
_DEFAULT_TEAM_COUNT = 8
_FIFA_LINK = "https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026/tickets"
_SAMPLE_DATA = pathlib.Path(__file__).resolve().parent.parent / "ingest" / "sample_data.json"

_provider: EstimatedPriceProvider | None = None


def _get_provider() -> EstimatedPriceProvider:
    global _provider
    if _provider is None:
        _provider = EstimatedPriceProvider()
    return _provider


def _default_teams(data: TournamentData, count: int = _DEFAULT_TEAM_COUNT) -> list[str]:
    """Top-ranked nations present in the tournament, by the team-strength proxy.

    Stands in for "FIFA nation rankings" when the user names no teams. Derived
    from the loaded data so the defaults are always teams the tournament
    actually contains.
    """
    teams = {s.team for group in data.groups for s in group.standings}
    return sorted(teams, key=lambda t: (-team_strength(t), t))[:count]


@dataclass
class _Candidate:
    """A (user team, physical slot) pairing flowing through price -> score."""

    match: Match
    slot_id: str
    my_team: str
    opponent: str | None
    group: str | None
    position: int | None  # None = group match; 1/2 = group winner/runner-up
    probability: float
    price: PriceEstimate | None = None


class AgentState(TypedDict, total=False):
    preferences: Preferences
    tournament: TournamentData
    today: date
    group_probabilities: dict[str, dict[str, FinishProbabilities]]
    candidates: list[_Candidate]
    opportunities: list[Opportunity]


# --- Nodes ------------------------------------------------------------------


def load_prefs(state: AgentState) -> dict:
    if state.get("preferences") is None:
        return {"preferences": Preferences()}
    return {}


def ingest(state: AgentState) -> dict:
    # Tests inject tournament data directly; otherwise load the bundled sample.
    if state.get("tournament") is not None:
        return {}
    return {"tournament": load_fixture(_SAMPLE_DATA)}


def project(state: AgentState) -> dict:
    data: TournamentData = state["tournament"]
    prefs: Preferences = state["preferences"]
    user_teams = {t.lower() for t in prefs.teams}
    if not user_teams:
        # No teams chosen: default to the strongest nations in the tournament.
        user_teams = {t.lower() for t in _default_teams(data)}

    group_probs = {g.name: group_finish_probabilities(g) for g in data.groups}
    # Map each group's lowercased team names back to their canonical form.
    group_names = {
        g.name: {s.team.lower(): s.team for s in g.standings} for g in data.groups
    }
    # Argmax projection per slot, used only to name the likely opponent.
    slot_proj = {p.slot_id: p for p in project_slots(data)}

    candidates: list[_Candidate] = []
    for match in data.matches:
        if match.group is not None:
            if match.played:
                continue  # already happened — not a future opportunity
            for side, mine, opp in (
                ("home", match.home_team, match.away_team),
                ("away", match.away_team, match.home_team),
            ):
                if mine and mine.lower() in user_teams:
                    candidates.append(
                        _Candidate(
                            match=match,
                            slot_id=f"M{match.match_number}-{side}",
                            my_team=mine,
                            opponent=opp,
                            group=match.group,
                            position=None,
                            probability=1.0,
                        )
                    )
            continue

        # Knockout match: each side is a group placeholder.
        for side, placeholder in (("home", match.home_team), ("away", match.away_team)):
            parsed = parse_placeholder(placeholder)
            if parsed is None:
                continue
            group_name, position = parsed
            probs = group_probs.get(group_name, {})
            names = group_names.get(group_name, {})
            for team_lower in user_teams:
                if team_lower not in names:
                    continue
                team = names[team_lower]
                finish = probs.get(team)
                if finish is None:
                    continue
                probability = finish.p_first if position == 1 else finish.p_second
                if probability <= 0:
                    continue
                other_side = "away" if side == "home" else "home"
                other = slot_proj.get(f"M{match.match_number}-{other_side}")
                candidates.append(
                    _Candidate(
                        match=match,
                        slot_id=f"M{match.match_number}-{side}",
                        my_team=team,
                        opponent=other.projected_team if other else None,
                        group=group_name,
                        position=position,
                        probability=probability,
                    )
                )

    return {"group_probabilities": group_probs, "candidates": candidates}


def price(state: AgentState) -> dict:
    provider = _get_provider()
    today = state.get("today") or date.today()
    candidates = state.get("candidates", [])
    for c in candidates:
        days = (c.match.date - today).days if c.match.date else None
        c.price = provider.get_estimated_price(
            c.match,
            PriceContext(
                matchup_appeal=matchup_appeal_for(c.my_team, c.opponent),
                slot_probability=c.probability,
                days_to_match=days,
                category="cat1",
            ),
        )
    return {"candidates": candidates}


def score(state: AgentState) -> dict:
    prefs: Preferences = state["preferences"]
    opportunities: list[Opportunity] = []
    for c in state.get("candidates", []):
        if c.price is None:
            continue
        breakdown = score_fn(
            matchup_appeal=matchup_appeal_for(c.my_team, c.opponent),
            stage_weight=stage_weight_for(c.match.round),
            price_vs_anchor=c.price.premium,
            slot_probability=c.probability,
            matchup_vs_price_weight=prefs.matchup_vs_price_weight,
        )
        if prefs.max_price is not None and c.price.estimated_price > prefs.max_price:
            continue
        opportunities.append(_build_opportunity(c, breakdown.score))

    opportunities.sort(key=lambda o: o.score, reverse=True)
    return {"opportunities": opportunities[:_MAX_OPPORTUNITIES]}


# --- Opportunity assembly ---------------------------------------------------


def _venue_city(c: _Candidate) -> str:
    return c.match.venue.city if c.match.venue and c.match.venue.city else ""


def _reason(c: _Candidate) -> str:
    where = f" at {_venue_city(c)}" if _venue_city(c) else ""
    money = (
        f"est. ${c.price.estimated_price:,.0f} vs ${c.price.face_value:,.0f} "
        f"face (estimate)"
    )
    if c.position is None:
        return f"{c.my_team} face {c.opponent} in the group stage{where} - {money}."
    return (
        f"{c.my_team} have a {c.probability:.0%} shot at this {c.match.round} "
        f"slot{where} - {money}."
    )


def _build_opportunity(c: _Candidate, score_value: float) -> Opportunity:
    match = c.match
    venue = match.venue
    if c.position is None:
        label = f"{match.home_team} vs {match.away_team}"
    else:
        label = f"{c.my_team} vs {c.opponent or 'TBD'}"
    return Opportunity(
        slot_id=c.slot_id,
        match_label=label,
        round=match.round,
        venue=venue.name if venue else "",
        city=venue.city if venue else "",
        country=venue.country if venue else "",
        date=match.date,
        projected_team=c.my_team,
        probability=c.probability,
        face_value=c.price.face_value,
        estimated_price=c.price.estimated_price,
        is_estimate=c.price.is_estimate,
        score=score_value,
        reason=_reason(c),
        link=_FIFA_LINK,
    )


# --- Graph wiring -----------------------------------------------------------


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("load_prefs", load_prefs)
    graph.add_node("ingest", ingest)
    graph.add_node("project", project)
    graph.add_node("price", price)
    graph.add_node("score", score)
    graph.add_edge(START, "load_prefs")
    graph.add_edge("load_prefs", "ingest")
    graph.add_edge("ingest", "project")
    graph.add_edge("project", "price")
    graph.add_edge("price", "score")
    graph.add_edge("score", END)
    return graph.compile()


_compiled = None


def get_graph():
    global _compiled
    if _compiled is None:
        _compiled = build_graph()
    return _compiled


def run_preview(
    preferences: Preferences,
    *,
    tournament: TournamentData | None = None,
    today: date | None = None,
) -> list[Opportunity]:
    """Run the agent (no email) and return ranked opportunities."""
    state: AgentState = {"preferences": preferences, "today": today or date.today()}
    if tournament is not None:
        state["tournament"] = tournament
    result = get_graph().invoke(state)
    return result.get("opportunities", [])
