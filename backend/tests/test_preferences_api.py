"""GET/PUT /preferences via the test client, against a throwaway tmp_path DB."""

from app.api import preferences as preferences_api
from app.config import Settings
from app.main import app


def _use_temp_db(tmp_path) -> str:
    """Point the preferences routes at an isolated SQLite file for one test."""
    db = str(tmp_path / "prefs.db")
    app.dependency_overrides[preferences_api._settings_dep] = lambda: Settings(
        database_path=db
    )
    return db


def test_get_defaults_when_nothing_saved(client, tmp_path):
    _use_temp_db(tmp_path)
    try:
        resp = client.get("/preferences")
        assert resp.status_code == 200
        data = resp.json()
        assert data["teams"] == []
        assert data["max_price"] is None
        assert data["matchup_vs_price_weight"] == 0.5
        assert data["email"] is None
    finally:
        app.dependency_overrides.clear()


def test_put_saves_and_get_reads_it_back(client, tmp_path):
    _use_temp_db(tmp_path)
    try:
        put = client.put(
            "/preferences",
            json={
                "teams": ["Brazil", "Mexico"],
                "max_price": 400,
                "matchup_vs_price_weight": 0.8,
                "email": "fan@example.com",
            },
        )
        assert put.status_code == 200
        assert put.json()["teams"] == ["Brazil", "Mexico"]

        got = client.get("/preferences").json()
        assert got["teams"] == ["Brazil", "Mexico"]
        assert got["max_price"] == 400
        assert got["matchup_vs_price_weight"] == 0.8
        assert got["email"] == "fan@example.com"
    finally:
        app.dependency_overrides.clear()


def test_put_parses_plain_language_text(client, tmp_path):
    # No API key in tests -> rule-based parser; it should pull teams from text.
    _use_temp_db(tmp_path)
    try:
        resp = client.put(
            "/preferences",
            json={"raw_text": "I want to follow Brazil and Mexico, budget $300"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "Brazil" in data["teams"] and "Mexico" in data["teams"]
        assert data["max_price"] == 300
        assert data["raw_text"] == "I want to follow Brazil and Mexico, budget $300"
    finally:
        app.dependency_overrides.clear()


def test_structured_controls_override_parsed_text(client, tmp_path):
    # Text says Argentina; the explicit team chips say Brazil — chips win.
    _use_temp_db(tmp_path)
    try:
        resp = client.put(
            "/preferences",
            json={"raw_text": "I only care about Argentina", "teams": ["Brazil"]},
        )
        assert resp.status_code == 200
        assert resp.json()["teams"] == ["Brazil"]
    finally:
        app.dependency_overrides.clear()
