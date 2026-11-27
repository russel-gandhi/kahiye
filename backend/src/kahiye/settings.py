"""Configuration from environment variables (or a .env file). Every key is optional: the app must
start with none of them, and each feature reports "key not set" instead of crashing."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # LiveKit. Defaults match `livekit-server --dev`, whose devkey/secret are public placeholders.
    livekit_url: str = "ws://localhost:7880"
    livekit_public_url: str = ""  # what browsers connect to, if different from livekit_url
    livekit_api_key: str = "devkey"
    livekit_api_secret: str = "secret"

    sarvam_api_key: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-5-5"

    bhashini_user_id: str = ""
    bhashini_api_key: str = ""
    bhashini_pipeline_id: str = ""  # from the Bhashini dashboard

    cors_origins: str = "*"

    @property
    def sarvam_ready(self) -> bool:
        return bool(self.sarvam_api_key)

    @property
    def anthropic_ready(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def bhashini_ready(self) -> bool:
        return bool(self.bhashini_user_id and self.bhashini_api_key and self.bhashini_pipeline_id)

    def status(self) -> dict[str, bool]:
        return {
            "sarvam": self.sarvam_ready,
            "anthropic": self.anthropic_ready,
            "bhashini": self.bhashini_ready,
        }


@lru_cache(maxsize=1)
def settings() -> Settings:
    return Settings()
