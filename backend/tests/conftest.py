"""Shared pytest fixtures."""

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


@pytest.fixture(autouse=True)
def _offline_settings(monkeypatch):
    """Keep the whole suite offline and deterministic regardless of a dev .env.

    A real ANTHROPIC_API_KEY or SMTP creds in .env would otherwise make the
    default settings path hit the live API/SMTP during tests. Blanking these
    env vars overrides .env, and clearing the cached Settings ensures it's
    re-read per test. This makes local runs match CI (which has no .env).
    """
    for var in ("ANTHROPIC_API_KEY", "SMTP_HOST", "SMTP_USER", "SMTP_PASS", "RUN_DAILY_TOKEN"):
        monkeypatch.setenv(var, "")
    # Never hit the live feed in tests: the agent's default ingest uses the
    # bundled offline sample instead.
    monkeypatch.setenv("USE_LIVE_DATA", "false")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client() -> TestClient:
    """A test client that calls the FastAPI app in-process (no real network)."""
    return TestClient(app)
