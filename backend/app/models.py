"""Core domain models shared across the whole app.

These Pydantic models are the typed "shape" of the data that flows between
ingestion, projection, pricing, scoring, the digest, and the API. Defining
them once here keeps every layer speaking the same language, and Pydantic
validates the data (and serializes it to JSON for the API) for free.
"""

from __future__ import annotations

import datetime

from pydantic import BaseModel, Field

# --- User preferences -------------------------------------------------------


class Preferences(BaseModel):
    """What the user cares about. Drives ranking on the Preview path."""

    teams: list[str] = Field(default_factory=list)
    max_price: float | None = None
    # 0.0 = rank purely on price/value; 1.0 = rank purely on matchup appeal.
    matchup_vs_price_weight: float = 0.5
    email: str | None = None
    raw_text: str | None = None


# --- Ingested football data -------------------------------------------------


class Venue(BaseModel):
    name: str
    city: str
    country: str


class Match(BaseModel):
    match_number: int
    round: str
    group: str | None = None  # e.g. "Group A"; None for knockout matches
    played: bool = False  # True once a final score is in
    date: datetime.date | None = None
    venue: Venue | None = None
    home_team: str | None = None
    away_team: str | None = None


class Standing(BaseModel):
    team: str
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0
    points: int = 0

    @property
    def goal_difference(self) -> int:
        return self.goals_for - self.goals_against


class Group(BaseModel):
    name: str
    standings: list[Standing] = Field(default_factory=list)


# --- Output: a ranked opportunity ------------------------------------------


class OpportunityTeam(BaseModel):
    """A team of interest involved in an opportunity, with its own odds."""

    team: str
    probability: float  # P(this team fills its slot); 1.0 for confirmed group matches


class Opportunity(BaseModel):
    slot_id: str
    match_label: str
    round: str
    venue: str
    city: str
    country: str
    location: str = ""  # pre-joined "City, Country" (or venue); "" if unknown
    date: datetime.date | None = None
    # Headline = the highest-probability team; `teams` lists everyone involved.
    projected_team: str | None = None
    probability: float = 0.0
    teams: list[OpportunityTeam] = Field(default_factory=list)
    # Face value and estimate span the seat categories (Cat 4 -> Cat 1).
    face_value_low: float = 0.0
    face_value_high: float = 0.0
    estimated_price_low: float = 0.0
    estimated_price_high: float = 0.0
    is_estimate: bool = True
    score: float = 0.0
    reason: str = ""
    link: str = ""


class Snapshot(BaseModel):
    run_at: datetime.datetime
    opportunities: list[Opportunity] = Field(default_factory=list)
    # The preferences that produced this run — stored so the read-only demo can
    # render the setup panel and the cards from one consistent record.
    preferences: Preferences | None = None


# --- Ingestion output -------------------------------------------------------


class TournamentData(BaseModel):
    """Normalized result of ingesting a data source: the schedule + tables."""

    matches: list[Match] = Field(default_factory=list)
    groups: list[Group] = Field(default_factory=list)


# --- Projection -------------------------------------------------------------


class SlotProjection(BaseModel):
    """One physical team-slot in a knockout match and who is likely to fill it."""

    slot_id: str
    match_number: int
    round: str
    group: str | None = None  # the group that feeds this slot, if known
    position: int | None = None  # 1 = group winner, 2 = group runner-up
    placeholder: str | None = None  # raw bracket text, e.g. "Winner Group A"
    projected_team: str | None = None
    probability: float = 0.0  # P(projected_team fills this slot), 0..1
    date: datetime.date | None = None
    venue: Venue | None = None
