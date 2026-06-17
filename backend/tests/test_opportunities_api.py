"""GET /opportunities returns the latest stored snapshot (no agent run)."""

import datetime

from app.api import opportunities as opp_api
from app.config import Settings
from app.main import app
from app.models import Opportunity, OpportunityTeam, Preferences, Snapshot
from app.store import HistoryStore


def _override_db(tmp_path) -> str:
    db = str(tmp_path / "o.db")
    app.dependency_overrides[opp_api._settings_dep] = lambda: Settings(database_path=db)
    return db


def test_empty_record_when_nothing_stored(client, tmp_path):
    _override_db(tmp_path)
    try:
        data = client.get("/opportunities").json()
        assert data["run_at"] is None
        assert data["preferences"] is None
        assert data["opportunities"] == []
    finally:
        app.dependency_overrides.clear()


def test_returns_latest_snapshot_with_preferences_and_cards(client, tmp_path):
    db = _override_db(tmp_path)
    try:
        HistoryStore(db).save_snapshot(
            Snapshot(
                run_at=datetime.datetime(2026, 6, 17, 8, 0),
                preferences=Preferences(teams=["Brazil", "Mexico"], email="fan@x.com"),
                opportunities=[
                    Opportunity(
                        slot_id="M9",
                        match_label="Brazil vs Mexico",
                        round="Matchday 2",
                        venue="",
                        city="",
                        country="",
                        teams=[OpportunityTeam(team="Brazil", probability=1.0)],
                        score=80.0,
                    )
                ],
            )
        )
        data = client.get("/opportunities").json()
        assert data["run_at"].startswith("2026-06-17")
        assert data["preferences"]["teams"] == ["Brazil", "Mexico"]
        assert [o["slot_id"] for o in data["opportunities"]] == ["M9"]
    finally:
        app.dependency_overrides.clear()
