"""Configuration from environment variables (or a .env file). Every key is optional: the app must
start with none of them, and each feature reports "key not set" instead of crashing."""

from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SECRET_FIELDS = (
    "sarvam_api_key",
    "gemini_api_key",
    "groq_api_key",
    "bhashini_user_id",
    "bhashini_api_key",
    "bhashini_pipeline_id",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator(*SECRET_FIELDS, mode="before")
    @classmethod
    def _placeholder_is_unset(cls, v: object) -> object:
        """Values copied unchanged from .env.example ("your-sarvam-key") count as not set."""
        if isinstance(v, str):
            v = v.strip().strip("\"'")
            if not v or v.lower().startswith("your-") or v.lower().startswith("your_"):
                return ""
        return v

    # LiveKit. Defaults match `livekit-server --dev`, whose devkey/secret are public placeholders.
    livekit_url: str = "ws://localhost:7880"
    livekit_public_url: str = ""  # what browsers connect to, if different from livekit_url
    livekit_api_key: str = "devkey"
    livekit_api_secret: str = "secret"

    sarvam_api_key: str = ""

    # The brain's LLM. "gemini" (Google AI Studio key, free tier) or "groq" (free fallback).
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    # Flash-Lite: ~500 free requests/day vs ~20 for Flash (third-party readings of AI Studio,
    # Nov 2026). Check your project's limits in AI Studio and change this if needed.
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    # Hard cap on LLM requests per consultation, to protect a free daily quota.
    llm_max_calls_per_call: int = 40

    bhashini_user_id: str = ""
    bhashini_api_key: str = ""
    bhashini_pipeline_id: str = ""  # from the Bhashini dashboard

    cors_origins: str = "*"

    @property
    def sarvam_ready(self) -> bool:
        return bool(self.sarvam_api_key)

    @property
    def llm_ready(self) -> bool:
        key = self.groq_api_key if self.llm_provider == "groq" else self.gemini_api_key
        return bool(key)

    @property
    def bhashini_ready(self) -> bool:
        return bool(self.bhashini_user_id and self.bhashini_api_key and self.bhashini_pipeline_id)

    def make_llm(self):
        from .llm import make_llm

        return make_llm(self.llm_provider, self.gemini_api_key, self.gemini_model, self.groq_api_key, self.groq_model)

    def status(self) -> dict[str, bool]:
        return {
            "sarvam": self.sarvam_ready,
            "llm": self.llm_ready,
            "bhashini": self.bhashini_ready,
        }


@lru_cache(maxsize=1)
def settings() -> Settings:
    return Settings()
