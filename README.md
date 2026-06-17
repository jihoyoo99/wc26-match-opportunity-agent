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

## Deploy (Render + GitHub Actions)

The app ships as **one Docker image** (`Dockerfile`, multi-stage): it builds the
React UI and runs the FastAPI backend, which serves that UI plus the API on a
single origin. The deployed instance doubles as the **public read-only demo**.

### One-time setup

1. **Render** → New **Web Service** → connect this repo → runtime **Docker**
   (free plan). Render builds from the `Dockerfile` and redeploys on each push.
2. **Set environment variables in the Render dashboard** (never commit these):

   | Name | Purpose |
   |---|---|
   | `ANTHROPIC_API_KEY` | LLM preference-parse + digest narration (secret) |
   | `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASS` | sending the digest (password is a secret) |
   | `RUN_DAILY_TOKEN` | protects `/run-daily` (secret) |
   | `DEMO_MODE=true` | public read-only demo UI (locks the **UI only**, never `/run-daily`) |
   | `DIGEST_RECIPIENT` | where your daily digest is emailed (secret) |
   | `DIGEST_TEAMS` | your teams, comma-separated, e.g. `Brazil,Mexico,South Korea` |

   Optional: `DIGEST_MATCHUP_WEIGHT` (0–1, default 0.5), `DIGEST_MAX_PRICE`,
   `USE_LIVE_DATA` (defaults on).
3. **GitHub** → repo **Settings**: add **secret** `RUN_DAILY_TOKEN` (same value as
   Render) and **variable** `RENDER_URL` (e.g. `https://your-app.onrender.com`).

### What runs where

- **CI** (`.github/workflows/ci.yml`) — backend lint+tests and a frontend
  build/type-check on every push and PR.
- **Daily digest** (`.github/workflows/daily.yml`) — a scheduled cron (plus a
  manual "Run workflow" button) that POSTs `/run-daily` with the token. This is
  the scheduler; Render's free tier has no usable cron.

### Demo vs. your digest (kept fully separate)

- **Public demo** (`DEMO_MODE=true`): a disabled, prepopulated setup panel and
  the cards from a **committed seed snapshot** — stable and never empty, even on
  a fresh instance. The daily run never changes it.
- **Your digest**: `/run-daily` scores `DIGEST_TEAMS` and emails
  `DIGEST_RECIPIENT` from env — independent of the demo seed, the stored prefs,
  and the ephemeral filesystem.

### Honest free-tier caveats

- **Spin-down.** A free Render service sleeps after ~15 minutes idle; the first
  request after that cold-starts for ~30–60s (the daily workflow retries to
  absorb this).
- **Ephemeral storage.** No persistent disk on the free tier, so the SQLite file
  resets on every restart/deploy. Consequences: the demo always falls back to the
  committed seed (never empty), and the dedup ledger usually starts empty each
  daily run — so in practice the deployed digest is the **full ranked list each
  day** (dedup only suppresses repeats *within* one uptime). A local instance,
  with a persistent file, keeps full history and dedup.

## License

MIT — see `LICENSE`. This is an open-source, forkable tool: run your own copy.
