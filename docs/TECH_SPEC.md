# Tech Spec — World Cup 2026 Match Opportunity Agent

**Status:** Final for build
**Last updated:** 2026-06-17
**Companion doc:** PRODUCT_SPEC.md

---

## 1. Architecture overview

A self-hosted full-stack app. An interactive React frontend talks to a FastAPI backend over REST. The backend wraps a LangGraph agent that does the daily reasoning and can also be run on demand for live Preview. A SQLite store holds preferences, snapshots, and digests. A scheduled job runs the agent once a day and emails the digest. The LLM is used at exactly two points (preference parsing and digest narration) and never does arithmetic — all numbers are computed in Python.

```mermaid
flowchart TD
    U[User] --> FE[React frontend\n setup + dashboard]
    FE -->|GET/PUT prefs, POST preview| API[FastAPI backend]
    API --> AG[LangGraph agent]
    AG --> ST[(SQLite\n prefs, snapshots, digests)]
    AG -->|fetch| DATA[Football data\n fixtures, standings]
    AG -->|ranked opportunities| API
    API -->|JSON| FE
    CRON[Daily scheduler] --> AG
    AG -->|daily digest| MAIL[Email]
```

Two execution paths share the same agent:
- **Preview (interactive):** frontend → `POST /preview` → run agent with current prefs → return ranked opportunities to the UI. No email.
- **Daily (scheduled):** cron → run agent → persist → send email digest.

## 2. Tech stack

- **Backend:** Python 3.12, FastAPI, Uvicorn, LangGraph + `langchain-anthropic`, Pydantic, `httpx` (data fetch), SQLite (via `sqlite3` or SQLModel). Email via SMTP (`smtplib`) by default, or a transactional provider SDK.
- **Frontend:** React + Vite + TypeScript + Tailwind CSS. REST calls via `fetch`.
- **Serving:** FastAPI serves the built frontend's static files, so the whole app is a single service/single deploy.
- **Tooling:** `ruff` (lint/format), `pytest` (tests). Optional `pre-commit`.
- **Source/CI:** GitHub; GitHub Actions runs tests on push and (optionally) acts as the free daily scheduler by hitting a protected run endpoint.
- **Deploy:** a free/low-cost host (Render / Railway / Fly). Free tiers have limits (sleeping services, cron availability) we confirm at deploy time; GitHub Actions can serve as the scheduler if the host's cron is limited.

## 3. Components

### 3.1 Frontend (`frontend/`)
- **Setup panel:** plain-language textarea; team chips; max-price input; price-vs-matchup slider; email field; Preview and Save buttons.
- **Dashboard:** ranked opportunity cards (match/slot, venue/city/country, stage, projected team + confidence, estimated price vs face anchor with estimate label, score, one-line reason, verify-on-FIFA link).
- **Read-only demo mode:** a `DEMO_MODE` flag that shows the setup panel read-only and prepopulated (inputs disabled, no Preview/Save) and renders the panel + cards from the latest stored snapshot (`GET /opportunities`), for the public showcase — no live agent/LLM call on a visit.

### 3.2 Backend API (`backend/app/api/`)
- `GET /preferences` / `PUT /preferences` — read/update prefs (parses plain language via one LLM call on update).
- `POST /preview` — run the agent now with current prefs; return ranked opportunities. No email.
- `GET /opportunities` — return the latest stored digest.
- `POST /run-daily` — protected (token); runs agent, persists, emails. Called by the scheduler.
- `GET /health`.

### 3.3 Agent (`backend/app/agent/`) — LangGraph nodes
`load_prefs → ingest → project → price → score → compose → persist → notify`
- Typed shared state; each node a pure-ish function. Side effects only in `ingest`, `persist`, `notify`.
- `compose` and `notify` are skipped on the Preview path.

### 3.4 Match data ingestion (`backend/app/ingest/`)
- Primary: openfootball `worldcup.json` (no key). Optional: API-Football (`league=1`, `season=2026`) for fresher standings/bracket. Normalize to `Match`, `Group`, `Standing`, `Venue`.

### 3.5 Projection (`backend/app/projection/`)
- Physical slots (match number, stadium, date) are fixed in the data; only team assignment is unknown.
- Deterministic core: from standings (points, goal difference, matches remaining) estimate each team's group-finish probabilities, then map via the published bracket to downstream slots. The LLM does none of this math.

### 3.6 Price provider (`backend/app/pricing/`)
- `PriceProvider` interface: `get_anchor(match)`, `get_estimated_price(match, context)`.
- Default `EstimatedPriceProvider`: anchor = FIFA face value by category (`face_values.yaml`); estimate = anchor × premium(stage, matchup appeal, days-to-match, slot probability); `is_estimate=True` always.
- Future `LivePriceProvider`: same interface, real feed.

### 3.7 Scoring (`backend/app/scoring/`)
- Pure function. Inputs: matchup appeal, stage weight, price-vs-anchor ratio, slot probability, weighted by user's matchup-vs-price preference. **No geographic term in v1.** Output 0–100 score + component breakdown.

### 3.8 Digest composer (`backend/app/digest/`)
- One LLM call writes a one-line reason per item from already-computed numbers (which it must echo, not recompute). Deterministic template fallback so the digest always sends.

### 3.9 Email notifier (`backend/app/notify/`)
- `Notifier` interface; `EmailNotifier` (SMTP or provider) ships in v1. `SmsNotifier` is a future drop-in behind the same interface.

### 3.10 Store (`backend/app/store/`)
- SQLite. Tables: `preferences`, `snapshots`, `digests`, `alerts_sent`. Single source of truth for prefs and history.

## 4. Data model (initial)
- `Preferences(teams[], max_price, matchup_vs_price_weight, email, raw_text)`
- `Opportunity(slot_id, match_label, round, venue, city, country, date, projected_team, probability, face_value, estimated_price, is_estimate, score, reason, link)`
- `Snapshot(run_at, opportunities[])`

## 5. LLM usage & guardrails
- Anthropic API; default `claude-sonnet-4-6` (confirm current model string at build time).
- Used only in `PUT /preferences` (parse) and `compose` (narrate).
- Hard rule: the model never computes prices, probabilities, or scores — it receives them and may only phrase them.

## 6. Repo layout
```
worldcup-ticket-agent/
  README.md
  LICENSE
  .gitignore
  .env.example
  docs/ (PRODUCT_SPEC.md, TECH_SPEC.md, architecture.md)
  backend/
    pyproject.toml
    app/ (api/ agent/ ingest/ projection/ pricing/ scoring/ digest/ notify/ store/ config/ main.py)
    tests/ (fixtures/ test_*.py)
  frontend/
    package.json
    index.html
    src/ (components/ App.tsx main.tsx)
  .github/workflows/ (ci.yml, daily.yml)
```

## 7. Environment / secrets
`ANTHROPIC_API_KEY`, email creds (`SMTP_HOST/PORT/USER/PASS` or provider key), `RUN_DAILY_TOKEN`, optional `API_FOOTBALL_KEY`. Never committed; `.env` gitignored; `.env.example` documents names only. In production, set as host environment variables and GitHub Actions secrets.

## 8. Deployment & scheduling
- Build the frontend (`vite build`); FastAPI serves the static output plus the API as one service.
- Deploy the service to the chosen host; set env vars there.
- Daily run: host-native cron calling `/run-daily`, or a GitHub Actions scheduled workflow POSTing to `/run-daily` with `RUN_DAILY_TOKEN`. `workflow_dispatch` for manual runs and the demo.

## 9. Testing strategy
- Unit tests per node with fixture JSON (canned standings → known projection; known face value + premium → known estimate; known components → known score).
- A `--dry-run` / Preview path that runs the full graph without emailing.
- Recorded fixtures so tests don't hit the network; CI smoke test on every push.

## 10. Build sequence for the session
1. Scaffold repo (backend + frontend), models, config, tests skeleton.
2. Backend: preference store + parser; ingestion (openfootball) + fixtures.
3. Projection + scoring (no distance) + tests.
4. Price provider (estimated) + face-value seed.
5. Agent graph wiring; `POST /preview` end-to-end (no email).
6. Digest composer + email notifier; `POST /run-daily`.
7. Frontend: setup panel + dashboard wired to the API; Preview live.
8. Serve frontend from FastAPI; SQLite persistence; dedupe.
9. GitHub Actions (CI + scheduled run); deploy to host; set secrets; verify a real run + a real email end-to-end.
10. README, architecture diagram, public demo mode, polish.

## 11. Limitations & terms
- Anchors to FIFA face value and estimates a premium; not a live secondary feed.
- Knockout projections are estimates.
- No scraping; no FIFA-marketplace access; no automated purchase.
- Respect API terms for any data source added later.
