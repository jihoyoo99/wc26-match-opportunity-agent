"""The preference parser maps plain text to structured Preferences.

The real LLM path is exercised here only via an injected fake (no network, no
key). The rule-based fallback is tested directly.
"""

from app.config import Settings
from app.preferences import ParsedPreferences, parse_preferences
from app.preferences.parser import (
    AnthropicPreferenceExtractor,
    RuleBasedPreferenceExtractor,
    _default_extractor,
)


class _FakeExtractor:
    """Stands in for the LLM: returns a canned ParsedPreferences."""

    def __init__(self, parsed: ParsedPreferences) -> None:
        self._parsed = parsed
        self.calls: list[str] = []

    def extract(self, text: str) -> ParsedPreferences:
        self.calls.append(text)
        return self._parsed


# --- Rule-based fallback ----------------------------------------------------


def test_fallback_extracts_teams_price_and_matchup_lean():
    prefs = parse_preferences(
        "I love Brazil and France. I care more about the matchup than the "
        "price, budget around $400.",
        extractor=RuleBasedPreferenceExtractor(),
    )
    assert set(prefs.teams) == {"Brazil", "France"}
    assert prefs.max_price == 400.0
    assert prefs.matchup_vs_price_weight == 0.7
    assert prefs.raw_text is not None


def test_fallback_extracts_price_lean():
    prefs = parse_preferences(
        "Just find me the cheapest tickets for Argentina, max 250.",
        extractor=RuleBasedPreferenceExtractor(),
    )
    assert prefs.teams == ["Argentina"]
    assert prefs.max_price == 250.0
    assert prefs.matchup_vs_price_weight == 0.3


def test_empty_text_yields_defaults_without_calling_extractor():
    fake = _FakeExtractor(ParsedPreferences(teams=["Spain"]))
    prefs = parse_preferences("   ", extractor=fake)
    assert fake.calls == []  # extractor not consulted for empty input
    assert prefs.teams == []
    assert prefs.max_price is None
    assert prefs.matchup_vs_price_weight == 0.5
    assert prefs.raw_text is None


# --- LLM path (via injected fake) -------------------------------------------


def test_llm_path_maps_parsed_fields_into_preferences():
    fake = _FakeExtractor(
        ParsedPreferences(teams=["Spain"], max_price=600.0, matchup_vs_price_weight=0.8)
    )
    prefs = parse_preferences("anything", extractor=fake)
    assert fake.calls == ["anything"]
    assert prefs.teams == ["Spain"]
    assert prefs.max_price == 600.0
    assert prefs.matchup_vs_price_weight == 0.8
    assert prefs.raw_text == "anything"


def test_weight_defaults_to_balanced_when_llm_returns_none():
    fake = _FakeExtractor(ParsedPreferences(teams=["Japan"], matchup_vs_price_weight=None))
    prefs = parse_preferences("go japan", extractor=fake)
    assert prefs.matchup_vs_price_weight == 0.5


# --- Extractor selection ----------------------------------------------------


def test_default_extractor_is_rule_based_without_api_key():
    extractor = _default_extractor(Settings(anthropic_api_key=None))
    assert isinstance(extractor, RuleBasedPreferenceExtractor)


def test_default_extractor_is_anthropic_with_api_key():
    extractor = _default_extractor(
        Settings(anthropic_api_key="sk-test-not-real", anthropic_model="claude-sonnet-4-6")
    )
    assert isinstance(extractor, AnthropicPreferenceExtractor)
