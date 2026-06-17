"""Parse a fan's plain-language preferences into a structured Preferences.

The LLM is used at exactly one point here: turning free text into three fields
(``teams``, ``max_price``, ``matchup_vs_price_weight``). It only *extracts and
interprets* stated preferences — it never computes prices, probabilities, or
scores. A rule-based fallback covers the no-API-key case and offline tests.
"""

from __future__ import annotations

import re
from typing import Protocol

from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.models import Preferences

# --- The shape the LLM is asked to return -----------------------------------


class ParsedPreferences(BaseModel):
    """The subset of fields extracted from free text (no email / raw_text)."""

    teams: list[str] = Field(default_factory=list)
    max_price: float | None = None
    # 0.0 = cares only about price/value, 1.0 = cares only about matchup appeal.
    matchup_vs_price_weight: float | None = None


class PreferenceExtractor(Protocol):
    """Anything that can turn free text into ParsedPreferences."""

    def extract(self, text: str) -> ParsedPreferences: ...


# --- LLM path (the real feature) --------------------------------------------

_SYSTEM_PROMPT = """\
You extract structured ticket preferences from a fan's plain-language \
description for a World Cup 2026 ticket assistant.

Return only what the text states or clearly implies. Do not invent teams, \
prices, or preferences that aren't there.

Fields:
- teams: national team names the fan wants to follow, as full country names \
(e.g. "United States", "South Korea"). Empty if none mentioned.
- max_price: the most the fan will pay per ticket, in US dollars, as a plain \
number. null if not mentioned.
- matchup_vs_price_weight: a number from 0 to 1 for how the fan trades off \
matchup appeal against price. 0 = cares only about best price/value; 1 = cares \
only about exciting matchups regardless of cost; 0.5 = balanced. null if the \
text gives no signal either way.

You only extract and interpret stated preferences. You never compute prices, \
probabilities, or scores."""


class AnthropicPreferenceExtractor:
    """Extract preferences with a single structured Anthropic call."""

    def __init__(self, api_key: str, model: str) -> None:
        import anthropic  # imported lazily so the fallback path needs no key

        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    def extract(self, text: str) -> ParsedPreferences:
        # messages.parse constrains the response to the schema and returns a
        # validated ParsedPreferences (or None if the model declined).
        response = self._client.messages.parse(
            model=self._model,
            max_tokens=1024,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": text}],
            output_format=ParsedPreferences,
        )
        return response.parsed_output or ParsedPreferences()


# --- Rule-based fallback (no key, deterministic, offline-testable) ----------

_NATIONS = [
    "Argentina", "Brazil", "France", "England", "Spain", "Germany", "Portugal",
    "Netherlands", "Belgium", "Croatia", "Italy", "Uruguay", "Mexico",
    "United States", "Canada", "Japan", "South Korea", "Morocco", "Senegal",
    "Ghana", "Nigeria", "Cameroon", "Australia", "Denmark", "Switzerland",
    "Poland", "Colombia", "Ecuador", "Saudi Arabia", "Qatar", "Iran",
]
_ALIASES = {"usa": "United States", "holland": "Netherlands"}

_MATCHUP_PATTERNS = [
    r"matchup[s]? matter",
    r"care more about (?:the )?matchup",
    r"matchup[s]? (?:over|more than|rather than) price",
    r"price (?:doesn'?t|does not) matter",
    r"regardless of (?:the )?price",
    r"don'?t care about price",
    r"big(?:gest)? (?:games|matchups)",
    r"best matchups",
]
_PRICE_PATTERNS = [
    r"cheap(?:est)?",
    r"lowest price",
    r"best value",
    r"price matters? (?:most|more)",
    r"as cheap as possible",
    r"care more about price",
    r"price (?:over|more than|rather than) matchup",
    r"budget[- ]?conscious",
    r"save money",
]


class RuleBasedPreferenceExtractor:
    """Best-effort keyword/number extraction. No network, fully deterministic."""

    def extract(self, text: str) -> ParsedPreferences:
        low = text.lower()
        return ParsedPreferences(
            teams=self._teams(low),
            max_price=self._price(low),
            matchup_vs_price_weight=self._weight(low),
        )

    @staticmethod
    def _teams(low: str) -> list[str]:
        found: list[str] = []
        for nation in _NATIONS:
            if re.search(rf"\b{re.escape(nation.lower())}\b", low):
                found.append(nation)
        for alias, canon in _ALIASES.items():
            if re.search(rf"\b{re.escape(alias)}\b", low) and canon not in found:
                found.append(canon)
        return found

    @staticmethod
    def _price(low: str) -> float | None:
        m = re.search(r"\$\s*(\d[\d,]*)", low)
        if not m:
            m = re.search(
                r"(?:budget|under|below|max(?:imum)?|up to|no more than|less than)"
                r"\D{0,12}?(\d[\d,]*)",
                low,
            )
        return float(m.group(1).replace(",", "")) if m else None

    @staticmethod
    def _weight(low: str) -> float | None:
        matchup = sum(bool(re.search(p, low)) for p in _MATCHUP_PATTERNS)
        price = sum(bool(re.search(p, low)) for p in _PRICE_PATTERNS)
        if matchup > price:
            return 0.7
        if price > matchup:
            return 0.3
        if matchup and price:
            return 0.5
        return None


# --- Public entry point ------------------------------------------------------


def _default_extractor(settings: Settings | None) -> PreferenceExtractor:
    settings = settings or get_settings()
    if settings.anthropic_api_key:
        return AnthropicPreferenceExtractor(
            api_key=settings.anthropic_api_key,
            model=settings.anthropic_model,
        )
    return RuleBasedPreferenceExtractor()


def parse_preferences(
    text: str,
    *,
    extractor: PreferenceExtractor | None = None,
    settings: Settings | None = None,
) -> Preferences:
    """Turn free text into Preferences.

    Uses the Anthropic LLM when an API key is configured, otherwise the
    rule-based fallback. Pass ``extractor`` to inject a fake in tests.
    """
    text = (text or "").strip()
    if extractor is None:
        extractor = _default_extractor(settings)

    parsed = extractor.extract(text) if text else ParsedPreferences()

    return Preferences(
        teams=parsed.teams,
        max_price=parsed.max_price,
        # Fall back to a balanced weight when the text gives no signal.
        matchup_vs_price_weight=(
            parsed.matchup_vs_price_weight
            if parsed.matchup_vs_price_weight is not None
            else 0.5
        ),
        raw_text=text or None,
    )
