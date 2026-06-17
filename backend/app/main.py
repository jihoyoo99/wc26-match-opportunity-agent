"""FastAPI application entrypoint.

This is the object Uvicorn runs (``uvicorn app.main:app``). It wires together
the API routers: health, preferences (read/save the setup form), preview (live
re-rank, no email), and run-daily (the scheduled, emailed path).
"""

from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.preferences import router as preferences_router
from app.api.preview import router as preview_router
from app.api.run_daily import router as run_daily_router

app = FastAPI(title="World Cup 2026 Match Opportunity Agent")

app.include_router(health_router)
app.include_router(preferences_router)
app.include_router(preview_router)
app.include_router(run_daily_router)
