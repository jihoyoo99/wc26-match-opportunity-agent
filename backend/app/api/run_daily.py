"""POST /run-daily — protected endpoint the scheduler calls once a day.

Authenticates with the RUN_DAILY_TOKEN (sent as the X-Run-Token header), runs
the full daily agent path (compose + persist + notify), and emails the digest.
Gated only by the token — DEMO_MODE never disables it.

On the deployed (demo) instance the digest config comes from env (DIGEST_*), so
it scores the owner's real teams and emails the owner regardless of the demo
seed. A local owner instance with no DIGEST_* set falls back to its UI-saved
preferences.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException

from app.agent import run_daily
from app.config import Settings, get_settings
from app.models import Preferences
from app.notify import EmailNotifier, Notifier
from app.store import PreferenceStore

router = APIRouter()


def _settings_dep() -> Settings:
    return get_settings()


def _digest_preferences(settings: Settings) -> Preferences:
    """Whose teams/email the daily digest uses. Env DIGEST_* wins (deployed
    instance, survives the ephemeral FS); otherwise the UI-saved prefs (local)."""
    if settings.digest_recipient or settings.digest_teams:
        teams = [t.strip() for t in (settings.digest_teams or "").split(",") if t.strip()]
        return Preferences(
            teams=teams,
            email=settings.digest_recipient,
            matchup_vs_price_weight=settings.digest_matchup_weight,
            max_price=settings.digest_max_price,
        )
    return PreferenceStore(settings.database_path).load()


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

    prefs = _digest_preferences(settings)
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
