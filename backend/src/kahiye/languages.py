"""Language registry: loads languages.yaml and answers "who handles this language, with which code".

Everything else in Kahiye asks this module instead of hard-coding provider codes, so a new
language is one YAML entry.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml

Provider = Literal["sarvam", "bhashini"]
Step = Literal["stt", "translate", "tts"]

REGISTRY_FILE = Path(__file__).with_name("languages.yaml")


@dataclass(frozen=True)
class Language:
    code: str
    name: str
    native: str
    status: Literal["stable", "experimental"]
    stt: Provider
    translate: Provider
    tts: Provider
    mayura: bool
    codes: dict[str, str] = field(default_factory=dict)
    tts_fallback: str | None = None

    def provider(self, step: Step) -> Provider:
        return getattr(self, step)

    def code_for(self, provider: Provider) -> str:
        """The code this provider expects for this language, e.g. sarvam -> "hi-IN"."""
        try:
            return self.codes[provider]
        except KeyError:
            raise UnsupportedLanguage(f"{self.name} has no {provider} code") from None

    def to_public(self) -> dict:
        """What the frontend needs for the language picker."""
        return {
            "code": self.code,
            "name": self.name,
            "native": self.native,
            "status": self.status,
        }


class UnsupportedLanguage(ValueError):
    pass


class Registry:
    def __init__(self, languages: list[Language]):
        if not languages:
            raise ValueError("language registry is empty")
        self._by_code = {lang.code: lang for lang in languages}
        if len(self._by_code) != len(languages):
            raise ValueError("duplicate language codes in registry")
        for lang in languages:
            for step in ("stt", "translate", "tts"):
                lang.code_for(lang.provider(step))  # every provider used must have a code
            if lang.tts_fallback and lang.tts_fallback not in self._by_code:
                raise ValueError(f"{lang.code}: tts_fallback {lang.tts_fallback} is not a language")

    def get(self, code: str) -> Language:
        try:
            return self._by_code[code]
        except KeyError:
            raise UnsupportedLanguage(f"unknown language: {code}") from None

    def all(self) -> list[Language]:
        return list(self._by_code.values())

    def from_provider_code(self, provider: Provider, provider_code: str) -> Language | None:
        """Map a detected code back to ours, e.g. sarvam "kn-IN" -> Kannada. None if unknown."""
        wanted = provider_code.lower()
        for lang in self._by_code.values():
            if lang.codes.get(provider, "").lower() == wanted:
                return lang
        return None

    def phone_language(self, code: str) -> Language | None:
        """The language a phone caller actually gets: the language itself if ConversationRelay
        supports it, else its tts_fallback (Bhojpuri -> Hindi). None if neither works on the phone."""
        lang = self._by_code.get(code)
        if lang is None:
            return None
        if "twilio" in lang.codes:
            return lang
        fallback = self._by_code.get(lang.tts_fallback or "")
        return fallback if fallback and "twilio" in fallback.codes else None

    def phone_languages(self) -> list[Language]:
        """Languages a phone participant can pick (fallbacks included, e.g. Bhojpuri -> Hindi)."""
        return [lang for lang in self._by_code.values() if self.phone_language(lang.code)]

    def __contains__(self, code: str) -> bool:
        return code in self._by_code


def load(path: Path = REGISTRY_FILE) -> Registry:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return Registry([Language(**entry) for entry in data["languages"]])


@lru_cache(maxsize=1)
def registry() -> Registry:
    return load()
