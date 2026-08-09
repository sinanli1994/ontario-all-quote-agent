from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_path: Path = Path("data/ontario_all_quote.db")
    markets_file: Path = Path("data/markets.json")
    evidence_dir: Path = Path("evidence")
    profile_encryption_key: str | None = None
    log_level: str = "INFO"
    max_evidence_bytes: int = Field(default=5_000_000, gt=0)
    max_image_pixels: int = Field(default=20_000_000, gt=0)
    consent_policy_version: str = "mvp-1"

