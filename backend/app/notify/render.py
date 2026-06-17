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

_SCOPE_NOTE = (
    "Projections cover the group stage and the Round of 32. Deeper knockout rounds "
    "(Round of 16 onward) and best-third placement paths aren't projected yet."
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
            text=f"{body}\n\n{_SCOPE_NOTE}\n\n{_CAVEAT}\n",
            html=(
                f"<p>{body}</p><hr>"
                f"<p style='color:#666;font-size:12px'>{_SCOPE_NOTE}</p>"
                f"<p style='color:#666;font-size:12px'>{_CAVEAT}</p>"
            ),
        )

    text_lines = ["Your ranked World Cup 2026 ticket opportunities:\n"]
    html_items = []
    for i, o in enumerate(opportunities, 1):
        est_label = " (estimate)" if o.is_estimate else ""
        price = (
            f"est. ${o.estimated_price_low:,.0f}-${o.estimated_price_high:,.0f} vs "
            f"${o.face_value_low:,.0f}-${o.face_value_high:,.0f} face{est_label}"
        )
        when = o.date.isoformat() if o.date else ""
        # Join only non-empty fields so a missing venue or date leaves no
        # dangling separator. Skip the round if the label already states it.
        meta = [
            part
            for part in (
                o.round if o.round not in o.match_label else "",
                price,
                o.location,
                when,
            )
            if part
        ]
        text_lines.append(
            f"{i}. [{o.score:.0f}] {o.match_label}\n"
            f"   Teams: {_teams_str(o)}\n"
            f"   {' - '.join(meta)}\n"
            f"   {o.reason}\n"
            f"   Verify on FIFA: {o.link}\n"
        )
        html_items.append(
            f"<li style='margin-bottom:14px'>"
            f"<strong>{o.match_label}</strong> (score {o.score:.0f})<br>"
            f"Teams: {_teams_str(o)}<br>"
            f"{' &middot; '.join(meta)}<br>"
            f"<em>{o.reason}</em><br>"
            f"<a href='{o.link}'>Verify on FIFA</a></li>"
        )

    return RenderedDigest(
        subject=subject,
        text="\n".join(text_lines) + f"\n{_SCOPE_NOTE}\n\n{_CAVEAT}\n",
        html=(
            "<h2>World Cup 2026 ticket opportunities</h2>"
            f"<ol>{''.join(html_items)}</ol>"
            f"<hr><p style='color:#666;font-size:12px'>{_SCOPE_NOTE}</p>"
            f"<p style='color:#666;font-size:12px'>{_CAVEAT}</p>"
        ),
    )
