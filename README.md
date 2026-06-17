# World Cup 2026 Match Opportunity Agent

A self-hosted full-stack app with an AI agent that, each day, projects which
2026 World Cup match slots your preferred teams are likely to occupy, anchors
each against official FIFA face-value pricing, scores it, and emails you a
short ranked digest with reasons and links. You set it up in an interactive
UI; it recommends; **you buy.**

> **Status:** under active construction. See `docs/PRODUCT_SPEC.md` and
> `docs/TECH_SPEC.md` for the full design, and `docs/architecture.md` for a
> diagram.

## How it works (high level)

- A **React** frontend (setup + dashboard) talks to a **FastAPI** backend.
- The backend wraps a **LangGraph** agent:
  `load_prefs → ingest → project → price → score → compose → persist → notify`.
- A **SQLite** file stores preferences, snapshots, and digests.
- A daily scheduled run emails the digest. A live **Preview** runs the same
  agent on demand from the UI (no email).
- An LLM is used at exactly two points — parsing your plain-language
  preferences and narrating one-line reasons — and **never does arithmetic**.
  All numbers are computed in Python.

## Honest limitations (read before trusting a number)

- **Not live resale prices.** v1 anchors to **FIFA face value** and estimates a
  premium; every price is clearly labeled an **estimate**, not a live
  secondary-market listing.
- **Ticket validity caveat.** Tickets bought outside official FIFA platforms
  may be cancelled unless transferred via FIFA's official transfer feature.
  Each digest item links out to FIFA so you can verify the real price.
- **Projections are estimates, not guarantees.** Buying a knockout ticket early
  is a bet that your team reaches that slot.
- **Thin price history.** A mid-tournament start means early scoring leans on
  price-vs-face-value rather than long-term trends.
- **No automated purchase, ever.** A human is always in the loop.

## Repository layout

```
backend/    FastAPI app, the agent, ingestion, projection, pricing, scoring,
            digest, notifier, SQLite store, and tests.
frontend/   React + Vite + TypeScript + Tailwind UI.
docs/       Product spec, tech spec, architecture.
```

## Local development

Requirements: Python 3.12+, Node 18+, git.

```bash
# Backend (from repo root)
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -e "backend[dev]"   # Windows
# source backend/.venv/bin/activate && pip install -e "backend[dev]"  # macOS/Linux
backend/.venv/Scripts/python -m pytest backend/tests            # run the tests
backend/.venv/Scripts/python -m uvicorn app.main:app --app-dir backend --reload

# Frontend (from repo root)
npm --prefix frontend install
npm --prefix frontend run dev
```

Copy `.env.example` to `.env` and fill in values as features come online.

## License

MIT — see `LICENSE`. This is an open-source, forkable tool: run your own copy.
