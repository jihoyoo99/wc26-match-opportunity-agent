"""POST /run-daily: token gating + daily path via dependency overrides."""

from app.api import run_daily as run_daily_api
from app.config import Settings
from app.main import app
from app.notify import Notifier


class _NoopNotifier(Notifier):
    def __init__(self):
        self.calls = 0

    def send(self, subject, html, text, to):
        self.calls += 1


class _RecordingNotifier(Notifier):
    def __init__(self):
        self.sent = []

    def send(self, subject, html, text, to):
        self.sent.append({"to": to, "subject": subject})


def test_missing_token_is_rejected(client):
    # No RUN_DAILY_TOKEN configured in the env -> always 401.
    assert client.post("/run-daily").status_code == 401


def test_wrong_token_is_rejected(client, tmp_path):
    db = str(tmp_path / "t.db")
    app.dependency_overrides[run_daily_api._settings_dep] = lambda: Settings(
        run_daily_token="secret", database_path=db
    )
    try:
        resp = client.post("/run-daily", headers={"X-Run-Token": "wrong"})
        assert resp.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_valid_token_runs_the_daily_path(client, tmp_path):
    db = str(tmp_path / "t.db")
    app.dependency_overrides[run_daily_api._settings_dep] = lambda: Settings(
        run_daily_token="secret", database_path=db
    )
    app.dependency_overrides[run_daily_api._notifier_dep] = lambda: _NoopNotifier()
    try:
        resp = client.post("/run-daily", headers={"X-Run-Token": "secret"})
        assert resp.status_code == 200
        data = resp.json()
        assert "opportunities" in data and "emailed" in data
        # Empty store -> no saved email -> nothing sent, but the path ran.
        assert data["emailed"] is False
    finally:
        app.dependency_overrides.clear()


def test_digest_env_config_drives_email_even_in_demo_mode(client, tmp_path):
    # The deployed instance: DIGEST_* env supplies the owner's teams + email, and
    # DEMO_MODE must NOT block the token-protected email path.
    db = str(tmp_path / "t.db")
    notifier = _RecordingNotifier()
    app.dependency_overrides[run_daily_api._settings_dep] = lambda: Settings(
        run_daily_token="secret",
        database_path=db,
        demo_mode=True,
        digest_recipient="owner@example.com",
        digest_teams="Brazil,Mexico",
    )
    app.dependency_overrides[run_daily_api._notifier_dep] = lambda: notifier
    try:
        resp = client.post("/run-daily", headers={"X-Run-Token": "secret"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["recipient"] == "owner@example.com"  # env recipient, not stored prefs
        assert data["emailed"] is True
        assert data["opportunities"] > 0  # scored the env teams (Brazil/Mexico)
        assert notifier.sent and notifier.sent[0]["to"] == "owner@example.com"
    finally:
        app.dependency_overrides.clear()
