"""When the frontend is built, FastAPI serves it (single-service mode).

These skip when ``frontend/dist`` is absent (a pure-API CI run that didn't build
the UI), so they never fail the suite just because the frontend wasn't built.
"""

from pathlib import Path

import pytest

_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

pytestmark = pytest.mark.skipif(
    not (_DIST / "index.html").is_file(),
    reason="frontend not built (no frontend/dist)",
)


def test_root_serves_the_spa(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "World Cup 2026" in resp.text


def test_unknown_client_route_falls_back_to_index(client):
    # A non-API path returns the SPA shell, not a 404, so client routing works.
    resp = client.get("/some/deep/client/route")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]


def test_api_routes_still_win_over_the_spa(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
