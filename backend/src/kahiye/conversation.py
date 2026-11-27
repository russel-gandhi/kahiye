"""One shared timeline for the whole consultation.

Every utterance becomes a Turn with a stable id ("L7"). The original text is never overwritten;
translations are added next to it. The LLM reads the English view, and anything it claims must
cite these ids (the evidence pattern borrowed from wquguru/cicada, Apache-2.0).
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Literal

Role = Literal["doctor", "health_worker", "patient", "family", "kahiye"]

ROLE_LABEL: dict[str, str] = {
    "doctor": "Doctor",
    "health_worker": "Health worker",
    "patient": "Patient",
    "family": "Family",
    "kahiye": "Kahiye",
}


@dataclass
class Turn:
    id: str
    t: float  # seconds since the consultation started
    speaker_id: str
    speaker_name: str
    role: Role
    lang: str  # our language code ("hi", "bho", ...)
    original: str
    translations: dict[str, str] = field(default_factory=dict)  # lang -> text

    @property
    def english(self) -> str | None:
        return self.original if self.lang == "en" else self.translations.get("en")

    def text_for(self, lang: str) -> str | None:
        return self.original if lang == self.lang else self.translations.get(lang)

    def to_public(self) -> dict:
        return asdict(self)


def clock(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 60:02d}:{s % 60:02d}"


class Conversation:
    def __init__(self, started_at: float | None = None):
        self.started_at = started_at if started_at is not None else time.time()
        self.turns: list[Turn] = []

    def add(
        self,
        *,
        speaker_id: str,
        speaker_name: str,
        role: Role,
        lang: str,
        text: str,
        at: float | None = None,
    ) -> Turn:
        now = at if at is not None else time.time()
        turn = Turn(
            id=f"L{len(self.turns) + 1}",
            t=round(now - self.started_at, 2),
            speaker_id=speaker_id,
            speaker_name=speaker_name,
            role=role,
            lang=lang,
            original=text.strip(),
        )
        self.turns.append(turn)
        return turn

    def get(self, turn_id: str) -> Turn | None:
        for turn in self.turns:
            if turn.id == turn_id:
                return turn
        return None

    def ids(self) -> set[str]:
        return {t.id for t in self.turns}

    def render_for_llm(self, last: int | None = None) -> str:
        """The English view the brain reads: one line per turn, original kept when not English."""
        turns = self.turns[-last:] if last else self.turns
        lines = []
        for t in turns:
            who = f"{ROLE_LABEL.get(t.role, t.role)} {t.speaker_name}".strip()
            english = t.english or "(translation pending)"
            line = f"[{t.id} {clock(t.t)} {who} | spoke {t.lang}] {english}"
            if t.lang != "en":
                line += f"  (original: {t.original})"
            lines.append(line)
        return "\n".join(lines)

    def to_public(self) -> list[dict]:
        return [t.to_public() for t in self.turns]
