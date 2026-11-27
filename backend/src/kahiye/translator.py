"""One translate() for the whole app. Picks the engine per language pair (see routing.py), so
callers never know whether Sarvam or Bhashini did the work."""

from __future__ import annotations

from typing import Protocol

from . import routing
from .languages import Registry


class SarvamLike(Protocol):
    async def translate(self, text: str, src_code: str, dst_code: str, *, mayura: bool) -> str: ...


class BhashiniLike(Protocol):
    async def translate(self, text: str, src: str, dst: str) -> str: ...


class Translator:
    def __init__(self, registry: Registry, sarvam: SarvamLike, bhashini: BhashiniLike):
        self._registry = registry
        self._sarvam = sarvam
        self._bhashini = bhashini

    async def translate(self, text: str, src: str, dst: str) -> str:
        route = routing.pick(self._registry.get(src), self._registry.get(dst))
        if not route.needed or not text.strip():
            return text
        if route.engine == "bhashini":
            return await self._bhashini.translate(
                text, route.src.code_for("bhashini"), route.dst.code_for("bhashini")
            )
        return await self._sarvam.translate(
            text,
            route.src.code_for("sarvam"),
            route.dst.code_for("sarvam"),
            mayura=route.engine == "mayura",
        )

    async def to_many(self, text: str, src: str, targets: set[str]) -> dict[str, str]:
        """Translate into every listener language at once; a failed target is simply left out."""
        import asyncio

        targets = {t for t in targets if t != src}
        results = await asyncio.gather(
            *(self.translate(text, src, t) for t in targets), return_exceptions=True
        )
        return {t: r for t, r in zip(targets, results, strict=True) if isinstance(r, str)}
