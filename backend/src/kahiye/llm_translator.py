"""Translation through the configured LLM (Gemini by default), for phone calls.

Same interface as translator.Translator, so Consultation doesn't care which one it has. One request
translates a line into every listener's language at once: on a call, every extra round trip is
silence someone has to sit through.
"""

from __future__ import annotations

import json
import logging

from .languages import Registry
from .llm import LLM
from .providers import KeyNotSet, ProviderError

log = logging.getLogger("kahiye.llm_translator")

SYSTEM = """You translate one spoken line from a medical teleconsultation in India, for people \
listening on the phone. Translate meaning faithfully and naturally, the way a careful interpreter \
would say it out loud: short, plain, spoken register. Keep names, numbers, durations, medicine \
names and doses exactly. Translate forms of address by who is being addressed, never word for word: \
"डॉक्टर साहब", "बाबूजी" or "साहब" said to the doctor is "Doctor" in English (not "Father" or "Sir"), \
and "Doctor" said to a patient in Hindi is "डॉक्टर साहब". Never add, explain, soften or answer \
anything. Write Hindi and Marathi in Devanagari and Kannada in Kannada script. If the input is \
empty or noise, return it unchanged."""


def _schema(targets: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {t: {"type": "string"} for t in targets},
        "required": targets,
        "additionalProperties": False,
    }


class LLMTranslator:
    def __init__(self, registry: Registry, llm: LLM | None):
        self._registry = registry
        self._llm = llm
        self.calls = 0

    @property
    def ready(self) -> bool:
        return self._llm is not None

    async def translate(self, text: str, src: str, dst: str) -> str:
        if src == dst or not text.strip():
            return text
        out = await self.to_many(text, src, {dst})
        if dst not in out:
            raise ProviderError(f"no {dst} translation")
        return out[dst]

    async def to_many(self, text: str, src: str, targets: set[str]) -> dict[str, str]:
        targets_list = sorted(t for t in targets if t != src)
        if not targets_list or not text.strip():
            return {}
        if self._llm is None:
            raise KeyNotSet("LLM")
        names = {t: self._registry.get(t).name for t in [src, *targets_list]}
        user = (
            f"Source language: {names[src]}\n"
            f"Line: {text}\n\n"
            "Return JSON with these keys, each holding the line translated into that language: "
            + ", ".join(f'"{t}" = {names[t]}' for t in targets_list)
        )
        self.calls += 1
        raw = await self._llm.complete_json(SYSTEM, user, _schema(targets_list), 600)
        try:
            data = json.loads(raw) if raw else {}
        except ValueError:
            log.warning("translator returned non-JSON")
            data = {}
        return {t: v.strip() for t, v in data.items() if t in targets_list and isinstance(v, str) and v.strip()}
