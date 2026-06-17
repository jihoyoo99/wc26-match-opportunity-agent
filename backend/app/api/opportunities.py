"""GET /opportunities — the latest stored snapshot (no live agent, no LLM call).

This is what the public read-only demo reads on a visit: the preferences,
ranked opportunities, and run timestamp all come from one persisted record, so
the demo's setup panel and its cards are always in agreement.
"""

import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.config import Settings, get_settings
from app.models import Opportunity, Preferences
from app.store import HistoryStore

router = APIRouter()


class LatestSnapshot(BaseModel):
    """The newest run, or an all-empty record when nothing has been stored yet."""

    run_at: datetime.datetime | None = None
    preferences: Preferences | None = None
    opportunities: list[Opportunity] = []


def _settings_dep() -> Settings:
    return get_settings()


@router.get("/opportunities")
def opportunities(settings: Annotated[Settings, Depends(_settings_dep)]) -> LatestSnapshot:
    snapshot = HistoryStore(settings.database_path).latest_snapshot()
    if snapshot is None:
        return LatestSnapshot()
    return LatestSnapshot(
        run_at=snapshot.run_at,
        preferences=snapshot.preferences,
        opportunities=snapshot.opportunities,
    )
