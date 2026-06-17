"""Application settings, read from environment variables / a local .env file.

Every secret and tunable lives here so the rest of the code never reads
``os.environ`` directly. Nothing here is committed: real values come from a
gitignored ``.env`` in development and from host environment variables in
production. See ``.env.example`` for the list of names.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- LLM (used only for preference parsing + digest narration) ---
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-4-6"

    # --- Email (daily digest over SMTP) ---
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_pass: str | None = None

    # --- Protects the scheduled /run-daily endpoint ---
    run_daily_token: str | None = None

    # --- Optional: fresher standings from API-Football ---
    api_football_key: str | None = None

    # --- Live data feed (openfootball). Off => use the bundled offline sample,
    # which keeps tests/dev deterministic and network-free. ---
    use_live_data: bool = True
    live_data_ttl_seconds: int = 1800

    # --- Storage ---
    database_path: str = "worldcup_agent.db"

    # --- Public read-only demo flag (locks the UI only; never /run-daily) ---
    demo_mode: bool = False

    # --- Owner's daily digest config (the deployed instance). Kept in env so it
    # survives the ephemeral filesystem and stays independent of the demo seed.
    # digest_recipient is a secret (set in Render); digest_teams is non-secret.
    # When either is set, /run-daily uses these instead of the stored prefs. ---
    digest_recipient: str | None = None
    digest_teams: str | None = None  # comma-separated, e.g. "Brazil,Mexico"
    digest_matchup_weight: float = 0.5
    digest_max_price: float | None = None


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (read from env once per process)."""
    return Settings()
