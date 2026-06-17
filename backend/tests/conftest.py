"""Shared pytest fixtures."""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """A test client that calls the FastAPI app in-process (no real network)."""
    return TestClient(app)
