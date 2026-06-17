"""FastAPI application entrypoint.

Uvicorn runs this object (``uvicorn app.main:app``). It wires the API routers
(health, preferences, preview, run-daily) and, when a built frontend exists,
serves it too — so the whole app ships as a single service (one deploy, one
origin, no CORS).
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.config import router as config_router
from app.api.health import router as health_router
from app.api.opportunities import router as opportunities_router
from app.api.preferences import router as preferences_router
from app.api.preview import router as preview_router
from app.api.run_daily import router as run_daily_router

app = FastAPI(title="World Cup 2026 Match Opportunity Agent")

# Register API routers first so they always win over the SPA catch-all below.
app.include_router(health_router)
app.include_router(config_router)
app.include_router(preferences_router)
app.include_router(preview_router)
app.include_router(opportunities_router)
app.include_router(run_daily_router)

# The built frontend (``vite build`` -> ``frontend/dist``). Absent in pure-API
# and dev runs (the UI is served by Vite on :5173 then); present in the
# single-service production build. Path is resolved from this file, so it works
# regardless of the process's working directory.
_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def _mount_frontend(directory: Path) -> None:
    """Serve the built SPA: hashed assets, plus index.html for every app route."""
    app.mount("/assets", StaticFiles(directory=directory / "assets"), name="assets")
    index = directory / "index.html"

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        # Serve a real file if one matches (e.g. favicon); otherwise return the
        # SPA shell so client-side paths resolve to the app, not a 404.
        candidate = directory / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index)


if (_DIST / "index.html").is_file():
    _mount_frontend(_DIST)
