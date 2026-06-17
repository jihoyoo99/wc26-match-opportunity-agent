"""The daily path composes reasons and emails the digest (via fakes)."""

from datetime import date
from pathlib import Path

import pytest

from app.agent import run_daily
from app.ingest import load_fixture
from app.models import Preferences

FIXTURE = Path(__file__).parent / "fixtures" / "worldcup_2026_sample.json"
TODAY = date(2026, 6, 17)


@pytest.fixture
def tournament():
    return load_fixture(FIXTURE)


class _RecordingNotifier:
    def __init__(self):
        self.sent = []

    def send(self, subject, html, text, to):
        self.sent.append({"subject": subject, "html": html, "text": text, "to": to})


class _FakeNarrator:
    def narrate(self, opportunities):
        return {o.slot_id: f"LLM reason for {o.slot_id}" for o in opportunities}


def test_daily_composes_llm_reasons_and_emails(tournament):
    notifier = _RecordingNotifier()
    result = run_daily(
        Preferences(teams=["Brazil"], email="fan@test.com"),
        tournament=tournament,
        today=TODAY,
        narrator=_FakeNarrator(),
        notifier=notifier,
        recipient="fan@test.com",
    )
    assert result["sent"] is True
    assert len(notifier.sent) == 1
    assert notifier.sent[0]["to"] == "fan@test.com"
    # The (fake) LLM reasons replaced the templates.
    assert all("LLM reason for" in o.reason for o in result["opportunities"])
    assert "Brazil" in notifier.sent[0]["text"]


def test_daily_without_recipient_does_not_email(tournament):
    notifier = _RecordingNotifier()
    result = run_daily(
        Preferences(teams=["Brazil"]),
        tournament=tournament,
        today=TODAY,
        narrator=_FakeNarrator(),
        notifier=notifier,
        recipient=None,
    )
    assert result["sent"] is False
    assert notifier.sent == []
    assert result["opportunities"]  # still computed


def test_daily_falls_back_to_templates_without_narrator(tournament):
    # No narrator and no API key -> templated reasons, digest still sends.
    notifier = _RecordingNotifier()
    result = run_daily(
        Preferences(teams=["Brazil"]),
        tournament=tournament,
        today=TODAY,
        notifier=notifier,
        recipient="fan@test.com",
    )
    assert result["sent"] is True
    assert result["opportunities"]
    assert all("LLM reason for" not in o.reason for o in result["opportunities"])
