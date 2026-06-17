"""GET/PUT /preferences — read and update the user's saved preferences.

There is exactly one preferences record (single-user, self-hosted app).

- ``GET`` returns the saved record, or sensible defaults if nothing is saved.
- ``PUT`` accepts the current setup-form state: optional plain-language text
  plus the structured controls. It parses the text with one LLM call, lets any
  explicitly provided control override the parsed value, saves the result, and
  returns it — so the UI can reflect anything the parser filled in (for example
  team names pulled out of the free-text box).

The structured-override merge intentionally mirrors ``POST /preview`` so a
Preview and a Save of the same form produce the same effective preferences.
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.models import Preferences
from app.preferences import parse_preferences
from app.store import PreferenceStore

router = APIRouter()


class PreferencesRequest(Preferences):
    """Same fields as :class:`Preferences`, but every control is optional.

    ``None`` on a structured field means "not explicitly set in the form" — so
    the value parsed from ``raw_text`` is used instead. ``teams`` and
    ``matchup_vs_price_weight`` are widened to allow that ``None`` sentinel.
    """

    teams: list[str] | None = None
    matchup_vs_price_weight: float | None = None


def _settings_dep() -> Settings:
    return get_settings()


def _store_dep(settings: Annotated[Settings, Depends(_settings_dep)]) -> PreferenceStore:
    return PreferenceStore(settings.database_path)


@router.get("/preferences")
def get_preferences(
    store: Annotated[PreferenceStore, Depends(_store_dep)],
) -> Preferences:
    return store.load()


@router.put("/preferences")
def put_preferences(
    req: PreferencesRequest,
    store: Annotated[PreferenceStore, Depends(_store_dep)],
) -> Preferences:
    parsed = parse_preferences(req.raw_text or "")
    prefs = Preferences(
        teams=req.teams if req.teams is not None else parsed.teams,
        max_price=req.max_price if req.max_price is not None else parsed.max_price,
        matchup_vs_price_weight=(
            req.matchup_vs_price_weight
            if req.matchup_vs_price_weight is not None
            else parsed.matchup_vs_price_weight
        ),
        email=req.email,
        raw_text=req.raw_text,
    )
    store.save(prefs)
    return prefs
