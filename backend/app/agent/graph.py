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
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.config import get_settings
from app.digest import DigestNarrator, compose_reasons
from app.ingest import load_fixture, load_live
from app.models import (
    Match,
    Opportunity,
    OpportunityTeam,
    Preferences,
    Snapshot,
    TournamentData,
)
from app.notify import Notifier, render_digest
from app.pricing import EstimatedPriceProvider, PriceContext, PriceEstimate
from app.projection import (
    FinishProbabilities,
    group_finish_probabilities,
    parse_placeholder,
)
from app.projection import project as project_slots
from app.scoring import matchup_appeal_for, stage_weight_for, team_strength
from app.scoring import score as score_fn
from app.store import HistoryStore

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
    is_preview: bool
    group_probabilities: dict[str, dict[str, FinishProbabilities]]
    candidates: list[_Candidate]
    opportunities: list[Opportunity]
    narrator: DigestNarrator | None
    notifier: Notifier | None
    recipient: str | None
    db_path: str | None
    run_at: datetime
    new_opportunities: list[Opportunity]
    sent: bool


# --- Nodes ------------------------------------------------------------------


def load_prefs(state: AgentState) -> dict:
    if state.get("preferences") is None:
        return {"preferences": Preferences()}
    return {}


def ingest(state: AgentState) -> dict:
    # Tests inject tournament data directly. Otherwise: live feed (cached, with
    # snapshot fallback) in production, or the bundled offline sample when live
    # data is disabled (tests/dev) — keeping those runs deterministic.
    if state.get("tournament") is not None:
        return {}
    settings = get_settings()
    if settings.use_live_data:
        return {"tournament": load_live(ttl_seconds=settings.live_data_ttl_seconds)}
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
            ),
        )
    return {"candidates": candidates}


def score(state: AgentState) -> dict:
    prefs: Preferences = state["preferences"]

    # Score each surviving (team, slot) candidate.
    scored: list[tuple[_Candidate, float]] = []
    for c in state.get("candidates", []):
        if c.price is None:
            continue
        # Filter on the cheapest category: keep it if any seat is within budget.
        if prefs.max_price is not None and c.price.estimated_price_low > prefs.max_price:
            continue
        breakdown = score_fn(
            matchup_appeal=matchup_appeal_for(c.my_team, c.opponent),
            stage_weight=stage_weight_for(c.match.round),
            price_vs_anchor=c.price.premium,
            slot_probability=c.probability,
            matchup_vs_price_weight=prefs.matchup_vs_price_weight,
        )
        scored.append((c, breakdown.score))

    # One card per physical match: a match with several teams of interest is a
    # single (stronger) opportunity, not one duplicate per team.
    by_match: dict[int, list[tuple[_Candidate, float]]] = defaultdict(list)
    for item in scored:
        by_match[item[0].match.match_number].append(item)

    opportunities = [_build_card(items) for items in by_match.values()]
    opportunities.sort(key=lambda o: o.score, reverse=True)
    return {"opportunities": opportunities[:_MAX_OPPORTUNITIES]}


# --- Opportunity assembly ---------------------------------------------------


def _venue_city(match: Match) -> str:
    return match.venue.city if match.venue and match.venue.city else ""


def _location(match: Match) -> str:
    """Clean display location: 'City, Country' / city / venue name / ''."""
    v = match.venue
    if v is None:
        return ""
    if v.city and v.country:
        return f"{v.city}, {v.country}"
    return v.city or v.name or v.country or ""


def _join(names: list[str]) -> str:
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return f"{', '.join(names[:-1])} and {names[-1]}"


def _reason(headline: _Candidate, teams: list[OpportunityTeam]) -> str:
    where = f" at {_venue_city(headline.match)}" if _venue_city(headline.match) else ""
    p = headline.price
    money = (
        f"est. ${p.estimated_price_low:,.0f}-${p.estimated_price_high:,.0f} vs "
        f"${p.face_value_low:,.0f}-${p.face_value_high:,.0f} face (estimate)"
    )
    multi = len(teams) > 1

    if headline.position is None:  # confirmed group match
        if multi:
            who = _join([t.team for t in teams])
            return f"{who} (all yours) meet in the group stage{where} - {money}."
        return f"{teams[0].team} face {headline.opponent} in the group stage{where} - {money}."

    # Projected knockout slot. We list each team's own odds rather than blending
    # them into one number. Note this is a presentation choice, not a math
    # limit: same-group teams contesting one slot are mutually exclusive, so
    # their odds would validly add (Brazil 42% + Croatia 48% = 90% one of them
    # wins the group). We keep them separate because the buyer cares *which*
    # specific team lands there, and a blended figure hides that.
    if multi:
        odds = ", ".join(f"{t.team} {t.probability:.0%}" for t in teams)
        return f"Your teams could reach this {headline.match.round} slot{where} ({odds}) - {money}."
    return (
        f"{teams[0].team} have a {teams[0].probability:.0%} shot at this "
        f"{headline.match.round} slot{where} - {money}."
    )


def _build_card(items: list[tuple[_Candidate, float]]) -> Opportunity:
    # Headline drives ranking score, price, and match fields = highest score.
    headline, headline_score = max(items, key=lambda it: it[1])

    # Distinct teams of interest in this match, keeping each team's best odds.
    best_prob: dict[str, float] = {}
    for candidate, _ in items:
        best_prob[candidate.my_team] = max(
            best_prob.get(candidate.my_team, 0.0), candidate.probability
        )
    teams = [
        OpportunityTeam(team=team, probability=prob)
        for team, prob in sorted(best_prob.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    match = headline.match
    venue = match.venue
    if headline.position is None:
        # Confirmed match — both teams are known.
        label = f"{match.home_team} vs {match.away_team}"
    else:
        # Projected slot — which teams land here is uncertain, so label by the
        # slot (round + venue), not by teams. The candidate teams and their odds
        # are carried in `teams` and the reason line.
        spot = _venue_city(match) or (venue.name if venue else "")
        label = f"{match.round} - {spot}" if spot else match.round

    return Opportunity(
        slot_id=f"M{match.match_number}",
        match_label=label,
        round=match.round,
        venue=venue.name if venue else "",
        city=venue.city if venue else "",
        country=venue.country if venue else "",
        location=_location(match),
        date=match.date,
        projected_team=headline.my_team,
        probability=headline.probability,
        teams=teams,
        face_value_low=headline.price.face_value_low,
        face_value_high=headline.price.face_value_high,
        estimated_price_low=headline.price.estimated_price_low,
        estimated_price_high=headline.price.estimated_price_high,
        is_estimate=headline.price.is_estimate,
        score=headline_score,
        reason=_reason(headline, teams),
        link=_FIFA_LINK,
    )


# --- Daily-only nodes (skipped on the Preview path) -------------------------


def compose(state: AgentState) -> dict:
    # LLM-written reasons; compose_reasons falls back to the templated reasons
    # when there is no API key or the call fails, so the digest always sends.
    updated = compose_reasons(state.get("opportunities", []), narrator=state.get("narrator"))
    return {"opportunities": updated}


def persist(state: AgentState) -> dict:
    # Daily-only. Without a db_path (legacy callers / tests that don't opt in)
    # we skip persistence entirely, preserving prior behaviour.
    db_path = state.get("db_path")
    if not db_path:
        return {}
    run_at = state.get("run_at") or datetime.now(UTC)
    opportunities = state.get("opportunities", [])
    store = HistoryStore(db_path)
    # Always record the snapshot — even a nothing-new run updates the "as of"
    # timestamp, so "it ran, nothing new" stays distinguishable from "didn't run".
    # Store the preferences too, so the read-only demo renders the panel and the
    # cards from one consistent record.
    store.save_snapshot(
        Snapshot(run_at=run_at, opportunities=opportunities, preferences=state.get("preferences"))
    )
    return {"run_at": run_at, "new_opportunities": store.new_opportunities(opportunities)}


def notify(state: AgentState) -> dict:
    notifier = state.get("notifier")
    recipient = state.get("recipient")
    if notifier is None or not recipient:
        return {"sent": False}

    db_path = state.get("db_path")
    if not db_path:
        # Legacy path: no persistence/dedupe — email the full ranked list.
        digest = render_digest(state.get("opportunities", []))
        notifier.send(subject=digest.subject, html=digest.html, text=digest.text, to=recipient)
        return {"sent": True}

    # Deduped path: email only what's new. Nothing new => no email (the snapshot
    # was still recorded in persist, so the run is on record either way).
    new_opportunities = state.get("new_opportunities", [])
    if not new_opportunities:
        return {"sent": False}
    digest = render_digest(new_opportunities)
    notifier.send(subject=digest.subject, html=digest.html, text=digest.text, to=recipient)
    # Record the ledger + log the digest only after a successful send (a send
    # that raises never marks anything alerted).
    run_at = state.get("run_at") or datetime.now(UTC)
    store = HistoryStore(db_path)
    store.record_alerts(new_opportunities, run_at)
    store.save_digest(
        run_at,
        subject=digest.subject,
        text=digest.text,
        html=digest.html,
        opportunity_count=len(new_opportunities),
    )
    return {"sent": True}


def _route_after_score(state: AgentState) -> str:
    # Only an explicit daily run continues to compose/notify; Preview (or any
    # unspecified call) safely ends here, so no email is ever sent by accident.
    return "daily" if state.get("is_preview") is False else "preview"


# --- Graph wiring -----------------------------------------------------------


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("load_prefs", load_prefs)
    graph.add_node("ingest", ingest)
    graph.add_node("project", project)
    graph.add_node("price", price)
    graph.add_node("score", score)
    graph.add_node("compose", compose)
    graph.add_node("persist", persist)
    graph.add_node("notify", notify)
    graph.add_edge(START, "load_prefs")
    graph.add_edge("load_prefs", "ingest")
    graph.add_edge("ingest", "project")
    graph.add_edge("project", "price")
    graph.add_edge("price", "score")
    graph.add_conditional_edges(
        "score", _route_after_score, {"preview": END, "daily": "compose"}
    )
    graph.add_edge("compose", "persist")
    graph.add_edge("persist", "notify")
    graph.add_edge("notify", END)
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
    state: AgentState = {
        "preferences": preferences,
        "today": today or date.today(),
        "is_preview": True,
    }
    if tournament is not None:
        state["tournament"] = tournament
    result = get_graph().invoke(state)
    return result.get("opportunities", [])


def run_daily(
    preferences: Preferences,
    *,
    tournament: TournamentData | None = None,
    today: date | None = None,
    narrator: DigestNarrator | None = None,
    notifier: Notifier | None = None,
    recipient: str | None = None,
    db_path: str | None = None,
) -> dict:
    """Run the full daily path (compose + persist + notify).

    With a ``db_path`` the run records a snapshot, dedupes against the alert
    ledger, and emails only what's new. Returns the ranked opportunities and
    whether an email was actually sent.
    """
    state: AgentState = {
        "preferences": preferences,
        "today": today or date.today(),
        "is_preview": False,
    }
    if tournament is not None:
        state["tournament"] = tournament
    if narrator is not None:
        state["narrator"] = narrator
    if notifier is not None:
        state["notifier"] = notifier
    if recipient is not None:
        state["recipient"] = recipient
    if db_path is not None:
        state["db_path"] = db_path
    result = get_graph().invoke(state)
    return {
        "opportunities": result.get("opportunities", []),
        "sent": result.get("sent", False),
    }
