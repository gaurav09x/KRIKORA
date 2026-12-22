"""Central configuration for KRIKORA.

Brand name, database URL and all tunables live here so the brand can be
changed without code-wide edits.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT_DIR / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT_DIR / ".env"), env_file_encoding="utf-8", extra="ignore")

    brand_name: str = "KRIKORA"
    brand_tagline: str = "THE WORLD OF CRICKET. REIMAGINED."
    api_version: str = "v1"
    environment: str = "development"

    # PostgreSQL is the primary database. SQLite is supported for tests and
    # zero-setup local runs. Live changes reach the server through the auto-update pipeline.
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/krikora"
    sql_echo: bool = False

    # Data engine
    cricsheet_base_url: str = "https://cricsheet.org/downloads"
    data_dir: Path = DATA_DIR
    import_batch_size: int = 500
    download_timeout_seconds: int = 300

    # API
    cors_origins: list[str] = ["*"]
    rate_limit_per_minute: int = 240
    cache_ttl_seconds: int = 120
    admin_token: str = ""
    log_level: str = "INFO"

    # Live data: "disabled" (default), "cricketdata" or "sportmonks".
    # CricketData needs CRICKETDATA_API_KEY, SportMonks needs SPORTMONKS_API_KEY.
    # Keys stay in .env and are never sent to the app.
    live_provider: str = "disabled"
    sportmonks_api_key: str = ""
    cricketdata_api_key: str = ""

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / "reports"

    @property
    def manifests_dir(self) -> Path:
        return self.data_dir / "manifests"


@lru_cache
def get_settings() -> Settings:
    return Settings()
