"""GET /config reports the demo-mode flag the frontend branches on."""

from app.api import config as config_api
from app.config import Settings
from app.main import app


def test_demo_off_by_default(client):
    resp = client.get("/config")
    assert resp.status_code == 200
    assert resp.json() == {"demo_mode": False}


def test_demo_on_when_flagged(client):
    app.dependency_overrides[config_api._settings_dep] = lambda: Settings(demo_mode=True)
    try:
        assert client.get("/config").json() == {"demo_mode": True}
    finally:
        app.dependency_overrides.clear()
