"""Email rendering (pure) and EmailNotifier SMTP send (via a fake transport)."""

from app.config import Settings
from app.models import Opportunity, OpportunityTeam
from app.notify import EmailNotifier, render_digest


def _opp():
    return Opportunity(
        slot_id="M73",
        match_label="Brazil vs Argentina",
        round="Round of 16",
        venue="SoFi Stadium",
        city="Los Angeles",
        country="USA",
        location="Los Angeles, USA",
        projected_team="Brazil",
        probability=0.42,
        teams=[OpportunityTeam(team="Brazil", probability=0.42)],
        face_value_low=200.0,
        face_value_high=900.0,
        estimated_price_low=516.0,
        estimated_price_high=2322.0,
        is_estimate=True,
        score=22.0,
        reason="Brazil have a 42% shot at this Round of 16 slot.",
        link="https://fifa.example/verify",
    )


# --- Rendering --------------------------------------------------------------


def test_render_lists_item_and_caveat():
    d = render_digest([_opp()])
    assert "1 ticket opportunity" in d.subject
    for blob in (d.text, d.html):
        assert "Brazil vs Argentina" in blob
        assert "Los Angeles, USA" in blob
        assert "fifa.example/verify" in blob
        assert "estimate" in blob.lower()
        assert "verify the real price on fifa" in blob.lower()  # the caveat


def test_render_empty_is_graceful():
    d = render_digest([])
    assert "0 ticket opportunities" in d.subject
    assert "No opportunities" in d.text
    assert "face value" in d.text.lower()  # caveat still present


def test_render_suppresses_missing_venue_and_date():
    o = Opportunity(
        slot_id="M9", match_label="Brazil vs Croatia", round="Matchday 2",
        venue="", city="", country="", location="", date=None,
        teams=[OpportunityTeam(team="Brazil", probability=1.0)],
        face_value_low=560.0, face_value_high=2000.0,
        estimated_price_low=1447.0, estimated_price_high=5167.0, is_estimate=True,
        score=35.0, reason="r", link="https://x",
    )
    d = render_digest([o])
    assert " -  - " not in d.text  # no dangling text separators
    assert "&middot; &middot;" not in d.html  # no dangling html separators
    assert "Matchday 2" in d.text  # round still shown (not already in the label)


# --- EmailNotifier (fake SMTP) ----------------------------------------------


class _FakeSMTP:
    instances: list = []

    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.events = []
        _FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        self.events.append("starttls")

    def login(self, user, password):
        self.events.append(("login", user))

    def send_message(self, msg):
        self.events.append(("send", msg["To"], msg["Subject"]))
        self.sent = msg


def test_email_notifier_starttls_login_and_send():
    _FakeSMTP.instances.clear()
    notifier = EmailNotifier("smtp.test", 587, "me@test.com", "secret", smtp_factory=_FakeSMTP)
    notifier.send("Subj", "<b>hi</b>", "hi", "you@test.com")

    smtp = _FakeSMTP.instances[0]
    assert (smtp.host, smtp.port) == ("smtp.test", 587)
    assert "starttls" in smtp.events
    assert ("login", "me@test.com") in smtp.events
    assert ("send", "you@test.com", "Subj") in smtp.events
    # multipart/alternative carries both a text and an html part
    assert smtp.sent.get_content_type() == "multipart/alternative"


def test_from_settings_requires_host():
    assert EmailNotifier.from_settings(Settings(smtp_host=None)) is None
    built = EmailNotifier.from_settings(
        Settings(smtp_host="smtp.test", smtp_port=587, smtp_user="u@test.com", smtp_pass="pw")
    )
    assert isinstance(built, EmailNotifier)
