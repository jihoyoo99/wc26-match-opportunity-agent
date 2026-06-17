"""Digest composer.

Writes the one-line "reason" shown on each opportunity. The LLM is used at
exactly this point (and preference parsing) — it receives pre-computed facts
and may only phrase them; it never recomputes prices, probabilities, or scores.

A deterministic template fallback (the reason the score node already wrote) is
kept: if there is no API key or the LLM call fails, the digest still goes out
with the templated reasons untouched.
"""

from __future__ import annotations

import json
from typing import Protocol

from pydantic import BaseModel

from app.config import Settings, get_settings
from app.models import Opportunity

_SYSTEM_PROMPT = """\
You write the one-line "reason" shown under each ticket opportunity in a daily \
World Cup 2026 digest email.

You receive a JSON list of opportunities with PRE-COMPUTED facts. For each, \
write a single concise sentence (under ~25 words) a fan can trust at a glance.

Rules:
- Echo the given numbers exactly. NEVER recompute, re-rank, or invent any \
figure, team, probability, or price.
- Mention the team(s) of interest; for projected knockout slots include their \
probability; name the city/venue; give the estimated price range vs the \
face-value range (cheapest to priciest seat) and make clear the price is an \
estimate to verify on FIFA.
- Plain and factual. No hype, no emojis.
- Return exactly one reason per slot_id you are given, keyed by that slot_id."""


class _ReasonLine(BaseModel):
    slot_id: str
    reason: str


class _DigestReasons(BaseModel):
    reasons: list[_ReasonLine]


class DigestNarrator(Protocol):
    """Anything that can write a reason line per opportunity (keyed by slot_id)."""

    def narrate(self, opportunities: list[Opportunity]) -> dict[str, str]: ...


class AnthropicDigestNarrator:
    """Writes all reasons in one structured Anthropic call."""

    def __init__(self, api_key: str, model: str) -> None:
        import anthropic  # lazy: the fallback path needs no key

        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    @staticmethod
    def _facts(opp: Opportunity) -> dict:
        return {
            "slot_id": opp.slot_id,
            "match_label": opp.match_label,
            "round": opp.round,
            "teams": [
                {"team": t.team, "probability": round(t.probability, 3)} for t in opp.teams
            ],
            "city": opp.city,
            "country": opp.country,
            "date": opp.date.isoformat() if opp.date else None,
            "face_value_low": opp.face_value_low,
            "face_value_high": opp.face_value_high,
            "estimated_price_low": opp.estimated_price_low,
            "estimated_price_high": opp.estimated_price_high,
            "is_estimate": opp.is_estimate,
            "score": round(opp.score, 1),
        }

    def narrate(self, opportunities: list[Opportunity]) -> dict[str, str]:
        facts = [self._facts(o) for o in opportunities]
        response = self._client.messages.parse(
            model=self._model,
            max_tokens=2048,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": json.dumps(facts)}],
            output_format=_DigestReasons,
        )
        parsed = response.parsed_output
        if parsed is None:
            return {}
        return {line.slot_id: line.reason for line in parsed.reasons}


def _default_narrator(settings: Settings | None) -> DigestNarrator | None:
    settings = settings or get_settings()
    if settings.anthropic_api_key:
        return AnthropicDigestNarrator(settings.anthropic_api_key, settings.anthropic_model)
    return None


def compose_reasons(
    opportunities: list[Opportunity],
    *,
    narrator: DigestNarrator | None = None,
    settings: Settings | None = None,
) -> list[Opportunity]:
    """Replace each opportunity's reason with an LLM-written line.

    Falls back to the existing templated reasons when there is no narrator
    (no API key) or the narrator raises. Reasons for slot_ids the narrator
    omits are left as their templates.
    """
    if not opportunities:
        return opportunities

    if narrator is None:
        narrator = _default_narrator(settings)
    if narrator is None:
        return opportunities  # no LLM available — keep templates

    try:
        reasons = narrator.narrate(opportunities)
    except Exception:
        return opportunities  # LLM failed — keep templates so the digest still sends

    for opp in opportunities:
        written = reasons.get(opp.slot_id)
        if written:
            opp.reason = written
    return opportunities
