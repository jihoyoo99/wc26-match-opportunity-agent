"""Preference parsing.

Turns a fan's plain-language description into a structured Preferences object.
Two interchangeable paths sit behind one function: a real Anthropic LLM call
(the core feature) and a deterministic rule-based fallback that works with no
API key and lets tests run offline.
"""

from app.preferences.parser import (
    AnthropicPreferenceExtractor,
    ParsedPreferences,
    PreferenceExtractor,
    RuleBasedPreferenceExtractor,
    parse_preferences,
)

__all__ = [
    "AnthropicPreferenceExtractor",
    "ParsedPreferences",
    "PreferenceExtractor",
    "RuleBasedPreferenceExtractor",
    "parse_preferences",
]
