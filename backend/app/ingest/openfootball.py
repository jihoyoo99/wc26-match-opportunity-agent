"""Ingest openfootball-shaped World Cup data and normalize it.

openfootball ``worldcup.json`` lists rounds of matches with results, but not a
standings table — so we compute each group's table from the completed match
scores here (plain Python arithmetic; no LLM). Missing venue data degrades to
``None`` rather than failing.
"""

from __future__ import annotations

import json
import time
from collections import defaultdict
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import httpx

from app.models import Group, Match, Standing, TournamentData, Venue

# Pinned to a commit SHA (validated at step 8.5a) so the schema can't drift
# under us. fetch_live runs only in production; tests and dev use the bundled
# snapshot or the recorded sample. See docs/data_source.md.
OPENFOOTBALL_2026_SHA = "3d9e44b3244737b74277c66d454a71a62aa1e361"
OPENFOOTBALL_2026_URL = (
    "https://raw.githubusercontent.com/openfootball/worldcup.json/"
    f"{OPENFOOTBALL_2026_SHA}/2026/worldcup.json"
)

Score = tuple[int, int]


def _extract_score(raw_match: dict) -> Score | None:
    """Return (home, away) goals if the match has a final score, else None."""
    score = raw_match.get("score")
    if isinstance(score, dict):
        ft = score.get("ft")
        if isinstance(ft, (list, tuple)) and len(ft) == 2 and all(isinstance(x, int) for x in ft):
            return (ft[0], ft[1])
    s1, s2 = raw_match.get("score1"), raw_match.get("score2")
    if isinstance(s1, int) and isinstance(s2, int):
        return (s1, s2)
    return None


def _parse_venue(raw_match: dict) -> Venue | None:
    # Live data gives one ``ground`` string (e.g. "Boston (Foxborough)"); the
    # older format splits it into stadium/city/country. We surface ``ground`` as
    # the city so the existing display path ("City, Country" / city) shows it.
    ground = raw_match.get("ground")
    if ground:
        return Venue(name="", city=ground, country="")
    stadium = raw_match.get("stadium")
    city = raw_match.get("city")
    country = raw_match.get("country")
    if not (stadium or city or country):
        return None
    return Venue(name=stadium or "", city=city or "", country=country or "")


def _parse_date(raw_match: dict) -> date | None:
    raw_date = raw_match.get("date")
    if not raw_date:
        return None
    try:
        return date.fromisoformat(raw_date)
    except (ValueError, TypeError):
        return None


def _parse_match(raw_match: dict, round_name: str, match_number: int) -> Match:
    return Match(
        match_number=match_number,
        round=round_name,
        group=raw_match.get("group"),
        played=_extract_score(raw_match) is not None,
        date=_parse_date(raw_match),
        venue=_parse_venue(raw_match),
        home_team=raw_match.get("team1"),
        away_team=raw_match.get("team2"),
    )


def _standings_for(teams: set[str], results: list[tuple[str, str, Score]]) -> list[Standing]:
    table = {team: Standing(team=team) for team in teams}
    for home, away, (hs, as_) in results:
        h, a = table[home], table[away]
        h.played += 1
        a.played += 1
        h.goals_for += hs
        h.goals_against += as_
        a.goals_for += as_
        a.goals_against += hs
        if hs > as_:
            h.won += 1
            a.lost += 1
            h.points += 3
        elif hs < as_:
            a.won += 1
            h.lost += 1
            a.points += 3
        else:
            h.drawn += 1
            a.drawn += 1
            h.points += 1
            a.points += 1
    # FIFA group ordering (simplified): points, then goal difference, then
    # goals scored, then team name for a stable, deterministic result.
    return sorted(
        table.values(),
        key=lambda s: (-s.points, -s.goal_difference, -s.goals_for, s.team),
    )


def _iter_old(raw: dict) -> Iterator[tuple[dict, str, int]]:
    """Older openfootball shape: ``rounds[]`` of matches that carry their ``num``."""
    for rnd in raw.get("rounds", []):
        round_name = rnd.get("name", "")
        for raw_match in rnd.get("matches", []):
            num = raw_match.get("num")
            if num is not None:  # without a number we can't form a stable slot id
                yield raw_match, round_name, int(num)


def _iter_flat(raw: dict) -> Iterator[tuple[dict, str, int]]:
    """Live openfootball shape: a flat ``matches[]`` with no numbers — the match
    number is the 1-indexed position (group 1-72, R32 73-88, ... Final 104), and
    ``round`` lives on each match. Knockout placeholders (W74 etc.) resolve
    against these positional numbers.
    """
    for position, raw_match in enumerate(raw.get("matches", []), start=1):
        yield raw_match, raw_match.get("round", ""), position


def normalize(raw: dict) -> TournamentData:
    """Turn either openfootball shape into matches + derived standings tables.

    Detects the schema (older ``rounds[]`` vs live flat ``matches[]``) and feeds
    both through one builder. Standings are computed from completed group-match
    scores; knockout matches (no group) don't affect any table.
    """
    pairs = _iter_old(raw) if "rounds" in raw else _iter_flat(raw)

    matches: list[Match] = []
    group_teams: dict[str, set[str]] = defaultdict(set)
    group_results: dict[str, list[tuple[str, str, Score]]] = defaultdict(list)

    for raw_match, round_name, number in pairs:
        match = _parse_match(raw_match, round_name, number)
        matches.append(match)

        group = match.group
        if not group:
            continue
        if match.home_team:
            group_teams[group].add(match.home_team)
        if match.away_team:
            group_teams[group].add(match.away_team)
        score = _extract_score(raw_match)
        if score is not None and match.home_team and match.away_team:
            group_results[group].append((match.home_team, match.away_team, score))

    groups = [
        Group(name=group, standings=_standings_for(group_teams[group], group_results[group]))
        for group in sorted(group_teams)
    ]
    return TournamentData(matches=matches, groups=groups)


def load_fixture(path: str | Path) -> TournamentData:
    """Load and normalize a recorded openfootball-shaped JSON file."""
    with open(path, encoding="utf-8") as f:
        return normalize(json.load(f))


def fetch_live(
    url: str = OPENFOOTBALL_2026_URL,
    *,
    client: httpx.Client | None = None,
) -> TournamentData:
    """Fetch and normalize live data over HTTP. Not exercised by the test suite."""
    owns_client = client is None
    client = client or httpx.Client(timeout=30.0)
    try:
        response = client.get(url)
        response.raise_for_status()
        return normalize(response.json())
    finally:
        if owns_client:
            client.close()


# Bundled real snapshot (pinned to OPENFOOTBALL_2026_SHA): the offline fallback
# when a live fetch can't happen, and the live tests' data source.
SNAPSHOT_PATH = Path(__file__).resolve().parent / "openfootball_2026_snapshot.json"


def load_snapshot() -> TournamentData:
    """Load the bundled real snapshot (no network)."""
    return load_fixture(SNAPSHOT_PATH)


# In-process last-good cache. Preview re-runs the agent on every change, so we
# fetch at most once per TTL and reuse the result — fast, and kind to the feed.
_live_cache: dict[str, object] = {"data": None, "at": 0.0}


def _reset_live_cache() -> None:
    """Clear the cache (test hygiene)."""
    _live_cache["data"] = None
    _live_cache["at"] = 0.0


def load_live(
    *,
    url: str = OPENFOOTBALL_2026_URL,
    ttl_seconds: float = 1800,
    client: httpx.Client | None = None,
) -> TournamentData:
    """Live tournament data with a TTL cache and graceful fallbacks.

    Order: fresh cache -> live fetch -> last-good cache -> bundled snapshot. So
    the app never returns empty just because the feed is slow, down, or has
    drifted — the worst case is real but slightly stale data.
    """
    now = time.monotonic()
    cached = _live_cache["data"]
    if cached is not None and now - float(_live_cache["at"]) < ttl_seconds:
        return cached  # type: ignore[return-value]
    try:
        data = fetch_live(url, client=client)
    except Exception:
        if cached is not None:
            return cached  # type: ignore[return-value]
        return load_snapshot()
    _live_cache["data"] = data
    _live_cache["at"] = now
    return data
