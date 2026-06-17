"""Match data ingestion.

Primary source: openfootball worldcup.json (no key). Optional: API-Football
for fresher standings. Normalizes to Match / Group / Standing / Venue, and
derives group standings from completed match results.
"""

from app.ingest.openfootball import (
    OPENFOOTBALL_2026_SHA,
    OPENFOOTBALL_2026_URL,
    SNAPSHOT_PATH,
    fetch_live,
    load_fixture,
    load_live,
    load_snapshot,
    normalize,
)

__all__ = [
    "OPENFOOTBALL_2026_SHA",
    "OPENFOOTBALL_2026_URL",
    "SNAPSHOT_PATH",
    "fetch_live",
    "load_fixture",
    "load_live",
    "load_snapshot",
    "normalize",
]
