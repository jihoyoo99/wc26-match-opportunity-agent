"""POST /preview — run the agent now with the current form and return results.

The body carries the current (possibly unsaved) UI state: optional plain-language
text plus the structured controls. We parse the text, then let any explicitly
provided structured control override the parsed value, run the agent, and return
ranked opportunities. No email is sent on this path.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from app.agent import run_preview
from app.models import Opportunity, Preferences
from app.preferences import parse_preferences

router = APIRouter()


class PreviewRequest(BaseModel):
    raw_text: str | None = None
    teams: list[str] | None = None
    max_price: float | None = None
    matchup_vs_price_weight: float | None = None
    email: str | None = None


def _effective_preferences(req: PreviewRequest) -> Preferences:
    parsed = parse_preferences(req.raw_text or "")
    return Preferences(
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


@router.post("/preview")
def preview(req: PreviewRequest) -> list[Opportunity]:
    return run_preview(_effective_preferences(req))
