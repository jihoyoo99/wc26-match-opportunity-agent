"""The preference store saves and loads preferences correctly."""

from app.models import Preferences
from app.store import PreferenceStore
from app.store.db import connect


def test_load_returns_defaults_when_empty(tmp_path):
    store = PreferenceStore(str(tmp_path / "test.db"))
    prefs = store.load()
    assert prefs.teams == []
    assert prefs.max_price is None
    assert prefs.matchup_vs_price_weight == 0.5
    assert prefs.email is None


def test_save_then_load_round_trips(tmp_path):
    store = PreferenceStore(str(tmp_path / "test.db"))
    original = Preferences(
        teams=["Brazil", "France"],
        max_price=400.0,
        matchup_vs_price_weight=0.7,
        email="fan@example.com",
        raw_text="I love Brazil and France, budget about $400",
    )
    store.save(original)
    loaded = store.load()
    assert loaded == original


def test_save_is_single_row_upsert(tmp_path):
    db = str(tmp_path / "test.db")
    store = PreferenceStore(db)
    store.save(Preferences(teams=["Brazil"]))
    store.save(Preferences(teams=["Argentina"], max_price=250.0))

    loaded = store.load()
    assert loaded.teams == ["Argentina"]
    assert loaded.max_price == 250.0

    # Saving twice must not create a second row.
    conn = connect(db)
    try:
        count = conn.execute("SELECT COUNT(*) FROM preferences").fetchone()[0]
    finally:
        conn.close()
    assert count == 1
