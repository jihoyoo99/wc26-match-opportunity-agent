"""Match data ingestion.

Primary source: openfootball worldcup.json (no key). Optional: API-Football
for fresher standings. Normalizes to Match / Group / Standing / Venue, and
derives group standings from completed match results.
"""

from app.ingest.openfootball import (
    OPENFOOTBALL_2026_URL,
    fetch_live,
    load_fixture,
    normalize,
)

__all__ = [
    "OPENFOOTBALL_2026_URL",
    "fetch_live",
    "load_fixture",
    "normalize",
]
