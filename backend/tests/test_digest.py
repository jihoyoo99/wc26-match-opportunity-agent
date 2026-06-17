"""Digest composer: LLM reasons via a fake, with template fallback."""

from app.config import Settings
from app.digest import compose_reasons
from app.digest.compose import AnthropicDigestNarrator, _default_narrator
from app.models import Opportunity


class _FakeNarrator:
    def __init__(self, mapping: dict[str, str]) -> None:
        self.mapping = mapping
        self.calls = 0

    def narrate(self, opportunities):
        self.calls += 1
        return self.mapping


class _RaisingNarrator:
    def narrate(self, opportunities):
        raise RuntimeError("LLM unavailable")


def _opp(slot_id: str, reason: str = "templated reason") -> Opportunity:
    return Opportunity(
        slot_id=slot_id, match_label="X vs Y", round="Round of 16",
        venue="", city="", country="", reason=reason,
    )


def test_narrator_replaces_reasons():
    opps = [_opp("M73"), _opp("M74")]
    narrator = _FakeNarrator({"M73": "LLM reason 73", "M74": "LLM reason 74"})
    out = compose_reasons(opps, narrator=narrator)
    assert [o.reason for o in out] == ["LLM reason 73", "LLM reason 74"]


def test_no_narrator_keeps_templates():
    out = compose_reasons(
        [_opp("M73", "tmpl")], narrator=None, settings=Settings(anthropic_api_key=None)
    )
    assert out[0].reason == "tmpl"


def test_narrator_failure_falls_back_to_templates():
    out = compose_reasons([_opp("M73", "tmpl")], narrator=_RaisingNarrator())
    assert out[0].reason == "tmpl"


def test_missing_slot_ids_keep_their_templates():
    opps = [_opp("M73", "t73"), _opp("M74", "t74")]
    out = compose_reasons(opps, narrator=_FakeNarrator({"M73": "LLM 73"}))
    assert out[0].reason == "LLM 73"
    assert out[1].reason == "t74"  # narrator omitted M74


def test_empty_opportunities_short_circuits():
    fake = _FakeNarrator({})
    assert compose_reasons([], narrator=fake) == []
    assert fake.calls == 0


def test_default_narrator_selection():
    assert _default_narrator(Settings(anthropic_api_key=None)) is None
    narrator = _default_narrator(
        Settings(anthropic_api_key="sk-test-not-real", anthropic_model="claude-sonnet-4-6")
    )
    assert isinstance(narrator, AnthropicDigestNarrator)
