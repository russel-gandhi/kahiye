"""When is Kahiye allowed to speak?

A participant who talks too much is worse than none. Kahiye speaks only for:
- "addressed": someone said its name. Answered first, skips the cooldown.
- "reask": a question clearly didn't reach the listener; re-ask it in their language.
- "missing": the call is closing while an important intake item is still unasked.

And only when the room is quiet: nobody speaking, and at least QUIET_SECONDS since anyone
last spoke. Unsolicited interventions are rate-limited by COOLDOWN_SECONDS. Stale ideas expire:
a re-ask that waited 25 s no longer fits the conversation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

Kind = Literal["addressed", "reask", "missing"]

QUIET_SECONDS = 1.5
COOLDOWN_SECONDS = 30.0
EXPIRE_SECONDS = 25.0
PRIORITY: dict[str, int] = {"addressed": 0, "missing": 1, "reask": 2}

# Its name in the scripts people will actually use.
_WAKE = re.compile(r"\b(kahiye|kahiyeh|kahie)\b|कहिए|कहिये|ಕಹಿಯೆ", re.IGNORECASE)

# Phrases that usually mean the doctor is wrapping up (English, Hindi, Hinglish).
_CLOSING = re.compile(
    r"take care|that'?s all|that is all|we are done|get well soon|see you|follow up after"
    r"|bas itna|theek hai,? (dawa|dawai)|dhyan rakh|ध्यान रख|बस इतना",
    re.IGNORECASE,
)


def addresses_kahiye(text: str) -> bool:
    return bool(_WAKE.search(text))


def sounds_like_closing(text: str) -> bool:
    return bool(_CLOSING.search(text))


@dataclass
class Intervention:
    kind: Kind
    to_speaker: str  # participant id to address (their language is used)
    message_en: str  # what to say, in English; translated before speaking
    created_at: float
    about: str | None = None  # turn id it refers to


@dataclass
class Policy:
    pending: list[Intervention] = field(default_factory=list)
    last_spoke_at: float | None = None
    reminded: set[str] = field(default_factory=set)  # intake keys already reminded about

    def propose(self, item: Intervention) -> None:
        if item.kind == "missing" and item.about in self.reminded:
            return  # never nag twice about the same thing
        if any(p.kind == item.kind and p.about == item.about for p in self.pending):
            return
        self.pending.append(item)

    def next(self, now: float, someone_speaking: bool, last_speech_end: float | None) -> Intervention | None:
        """The intervention to speak now, or None. Removes it from the queue."""
        self.pending = [p for p in self.pending if now - p.created_at <= EXPIRE_SECONDS]
        if not self.pending or someone_speaking:
            return None
        if last_speech_end is not None and now - last_speech_end < QUIET_SECONDS:
            return None
        self.pending.sort(key=lambda p: (PRIORITY[p.kind], p.created_at))
        for p in self.pending:
            cooling = (
                p.kind != "addressed"
                and self.last_spoke_at is not None
                and now - self.last_spoke_at < COOLDOWN_SECONDS
            )
            if cooling:
                continue
            self.pending.remove(p)
            self.last_spoke_at = now
            if p.kind == "missing" and p.about:
                self.reminded.add(p.about)
            return p
        return None
