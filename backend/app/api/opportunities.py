"""GET /opportunities — what the dashboard / public demo reads (no agent run).

In DEMO_MODE it returns the committed seed snapshot directly: stable, never
empty (even on a fresh/restarted ephemeral instance), and independent of the
daily digest runs — so visitors' view can't be shifted by /run-daily. Off demo,
it returns the latest stored snapshot (preferences + cards from one record).
"""

import datetime
import json
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.config import Settings, get_settings
from app.models import Opportunity, Preferences
from app.store import HistoryStore

router = APIRouter()

# Committed, non-secret (no email) showcase snapshot for the public demo.
_SEED_PATH = Path(__file__).resolve().parents[1] / "store" / "seed_snapshot.json"


class LatestSnapshot(BaseModel):
    """The newest run, or an all-empty record when nothing has been stored yet."""

    run_at: datetime.datetime | None = None
    preferences: Preferences | None = None
    opportunities: list[Opportunity] = []


def _settings_dep() -> Settings:
    return get_settings()


def _seed_snapshot() -> LatestSnapshot:
    try:
        with open(_SEED_PATH, encoding="utf-8") as f:
            return LatestSnapshot.model_validate(json.load(f))
    except (OSError, ValueError):
        return LatestSnapshot()


@router.get("/opportunities")
def opportunities(settings: Annotated[Settings, Depends(_settings_dep)]) -> LatestSnapshot:
    if settings.demo_mode:
        return _seed_snapshot()
    snapshot = HistoryStore(settings.database_path).latest_snapshot()
    if snapshot is None:
        return LatestSnapshot()
    return LatestSnapshot(
        run_at=snapshot.run_at,
        preferences=snapshot.preferences,
        opportunities=snapshot.opportunities,
    )
