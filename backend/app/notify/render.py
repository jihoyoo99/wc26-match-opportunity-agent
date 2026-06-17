"""Render a ranked opportunity list into an email (subject + text + HTML).

Pure formatting — no I/O. Always carries the honest caveats: prices are
estimates anchored to FIFA face value (not live listings), and tickets must be
verified/bought on FIFA.
"""

from __future__ import annotations

from pydantic import BaseModel

from app.models import Opportunity

_CAVEAT = (
    "Prices are estimates anchored to FIFA published face value, not live resale "
    "listings. Always verify the real price on FIFA before buying. Tickets bought "
    "outside official FIFA platforms may be cancelled unless transferred via FIFA's "
    "official transfer feature."
)


class RenderedDigest(BaseModel):
    subject: str
    text: str
    html: str


def _teams_str(opp: Opportunity) -> str:
    if opp.teams:
        return ", ".join(f"{t.team} {t.probability:.0%}" for t in opp.teams)
    return opp.projected_team or "your team"


def render_digest(opportunities: list[Opportunity]) -> RenderedDigest:
    n = len(opportunities)
    subject = f"World Cup 2026 - {n} ticket opportunit{'y' if n == 1 else 'ies'} for you"

    if n == 0:
        body = "No opportunities matched your preferences today."
        return RenderedDigest(
            subject=subject,
            text=f"{body}\n\n{_CAVEAT}\n",
            html=f"<p>{body}</p><hr><p style='color:#666;font-size:12px'>{_CAVEAT}</p>",
        )

    text_lines = ["Your ranked World Cup 2026 ticket opportunities:\n"]
    html_items = []
    for i, o in enumerate(opportunities, 1):
        teams = _teams_str(o)
        loc = o.city + (f", {o.country}" if o.country else "")
        when = o.date.isoformat() if o.date else "TBD"
        est_label = " (estimate)" if o.is_estimate else ""
        text_lines.append(
            f"{i}. [{o.score:.0f}] {o.match_label} - {o.round}\n"
            f"   Teams: {teams}\n"
            f"   Est. ${o.estimated_price:,.0f} vs ${o.face_value:,.0f} face{est_label}"
            f" - {loc} - {when}\n"
            f"   {o.reason}\n"
            f"   Verify on FIFA: {o.link}\n"
        )
        html_items.append(
            f"<li style='margin-bottom:14px'>"
            f"<strong>{o.match_label}</strong> &mdash; {o.round} (score {o.score:.0f})<br>"
            f"Teams: {teams}<br>"
            f"Est. <strong>${o.estimated_price:,.0f}</strong> vs ${o.face_value:,.0f} "
            f"face{est_label} &middot; {loc} &middot; {when}<br>"
            f"<em>{o.reason}</em><br>"
            f"<a href='{o.link}'>Verify on FIFA</a></li>"
        )

    return RenderedDigest(
        subject=subject,
        text="\n".join(text_lines) + f"\n{_CAVEAT}\n",
        html=(
            "<h2>World Cup 2026 ticket opportunities</h2>"
            f"<ol>{''.join(html_items)}</ol>"
            f"<hr><p style='color:#666;font-size:12px'>{_CAVEAT}</p>"
        ),
    )
