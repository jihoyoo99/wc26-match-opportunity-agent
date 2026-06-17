"""POST /run-daily — protected endpoint the scheduler calls once a day.

Authenticates with the RUN_DAILY_TOKEN (sent as the X-Run-Token header), loads
saved preferences, runs the full daily agent path (compose + notify), and
emails the digest to the user's saved email. Returns a small summary.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException

from app.agent import run_daily
from app.config import Settings, get_settings
from app.notify import EmailNotifier, Notifier
from app.store import PreferenceStore

router = APIRouter()


def _settings_dep() -> Settings:
    return get_settings()


def _notifier_dep(settings: Annotated[Settings, Depends(_settings_dep)]) -> Notifier | None:
    return EmailNotifier.from_settings(settings)


@router.post("/run-daily")
def run_daily_endpoint(
    settings: Annotated[Settings, Depends(_settings_dep)],
    notifier: Annotated[Notifier | None, Depends(_notifier_dep)],
    x_run_token: Annotated[str | None, Header()] = None,
) -> dict:
    # Reject unless a token is configured AND the caller presents the right one.
    if not settings.run_daily_token or x_run_token != settings.run_daily_token:
        raise HTTPException(status_code=401, detail="Invalid or missing run token")

    prefs = PreferenceStore(settings.database_path).load()
    result = run_daily(
        prefs,
        notifier=notifier,
        recipient=prefs.email,
        db_path=settings.database_path,
    )
    return {
        "opportunities": len(result["opportunities"]),
        "emailed": result["sent"],
        "recipient": prefs.email,
    }
