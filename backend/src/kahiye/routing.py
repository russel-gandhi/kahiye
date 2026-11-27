"""Decides which translation model handles a language pair.

Rules (from Sarvam's docs, Nov 2026):
- Mayura (colloquial, sounds like a person) only does English <-> Indian language.
- sarvam-translate does Indian <-> Indian directly, but only in a formal style.
- Bhojpuri isn't on Sarvam at all: anything touching it goes to Bhashini.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .languages import Language, Registry

Engine = Literal["none", "mayura", "sarvam-translate", "bhashini"]


@dataclass(frozen=True)
class Route:
    engine: Engine
    src: Language
    dst: Language

    @property
    def needed(self) -> bool:
        return self.engine != "none"


def pick(src: Language, dst: Language) -> Route:
    if src.code == dst.code:
        return Route("none", src, dst)
    if src.translate == "bhashini" or dst.translate == "bhashini":
        return Route("bhashini", src, dst)
    if "en" in (src.code, dst.code) and src.mayura and dst.mayura:
        return Route("mayura", src, dst)
    return Route("sarvam-translate", src, dst)


def tts_language(lang: Language, registry: Registry, bhashini_ready: bool) -> Language:
    """The language Kahiye actually speaks in: falls back (e.g. Bhojpuri -> Hindi voice) when the
    language's TTS provider isn't available."""
    if lang.tts == "bhashini" and not bhashini_ready and lang.tts_fallback:
        return registry.get(lang.tts_fallback)
    return lang
