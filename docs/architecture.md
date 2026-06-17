# Architecture

This is a living document; the full diagram and write-up land in the final
polish chunk. For now it captures the system shape from `TECH_SPEC.md`.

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

- **Preview (interactive):** frontend → `POST /preview` → run agent with current
  prefs → return ranked opportunities to the UI. No email.
- **Daily (scheduled):** cron → run agent → persist → send email digest.

Agent node order:
`load_prefs → ingest → project → price → score → compose → persist → notify`.
`compose` and `notify` are skipped on the Preview path.
