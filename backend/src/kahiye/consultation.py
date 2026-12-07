"""One live consultation: the state and decisions, with no audio or networking.

agent.py feeds it transcripts and asks it what to say; everything here is testable with fakes.
It emits plain dict events that the agent broadcasts to every browser in the room.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from . import policy, routing
from .brain import Brain, Decision
from .conversation import Conversation, Role, Turn
from .intake import FIELDS, Intake, apply_update
from .languages import Registry
from .policy import Intervention, Policy
from .providers import KeyNotSet, ProviderError
from .translator import Translator

log = logging.getLogger("kahiye.consultation")

KAHIYE_ID = "kahiye"
BATCH_TURNS = 3  # think after this many new turns...
PAUSE_SECONDS = 4.0  # ...or once the room has been quiet this long


@dataclass
class Participant:
    id: str
    name: str
    role: Role
    lang: str  # our code; may change once auto-detect hears them
    auto: bool = False  # picked "Auto-detect" on the join screen

    def to_public(self) -> dict:
        return {"id": self.id, "name": self.name, "role": self.role, "lang": self.lang, "auto": self.auto}


class Consultation:
    def __init__(
        self,
        registry: Registry,
        translator: Translator,
        brain: Brain,
        started_at: float | None = None,
        bhashini_ready: bool = False,
        max_llm_calls: int = 40,
    ):
        self.registry = registry
        self.translator = translator
        self.brain = brain
        self.bhashini_ready = bhashini_ready
        self.max_llm_calls = max_llm_calls
        self._unthought: list[Turn] = []  # turns the brain hasn't seen yet
        self.conversation = Conversation(started_at)
        self.intake = Intake()
        self.policy = Policy()
        self.participants: dict[str, Participant] = {}

    # --- participants -------------------------------------------------------------------

    def join(self, pid: str, name: str, role: str, lang: str) -> dict:
        role = role if role in ("doctor", "health_worker", "patient", "family") else "family"
        auto = lang not in self.registry  # "auto" (or anything unknown): detect from speech
        self.participants[pid] = Participant(
            pid,
            name or role.replace("_", " ").title(),
            role,  # type: ignore[arg-type]
            "hi" if auto else lang,  # best first guess until we hear them
            auto,
        )
        return self.participants_event()

    def leave(self, pid: str) -> dict:
        self.participants.pop(pid, None)
        return self.participants_event()

    def participants_event(self) -> dict:
        return {"type": "participants", "participants": [p.to_public() for p in self.participants.values()]}

    def listener_languages(self) -> set[str]:
        return {p.lang for p in self.participants.values()} | {"en"}  # English always: the brain reads it

    # --- turns --------------------------------------------------------------------------

    async def hear(self, speaker_id: str, text: str, detected_lang: str | None = None, at: float | None = None):
        """A participant finished an utterance. Returns (turn event, the Turn) or (None, None)."""
        p = self.participants.get(speaker_id)
        if p is None or not text.strip():
            return None, None
        if detected_lang and detected_lang in self.registry and detected_lang != p.lang:
            p.lang = detected_lang  # auto-detect: trust what we actually heard
        turn = self.conversation.add(speaker_id=p.id, speaker_name=p.name, role=p.role, lang=p.lang, text=text, at=at)
        await self._translate(turn)
        self._unthought.append(turn)
        return {"type": "turn", "turn": turn.to_public()}, turn

    async def _translate(self, turn: Turn) -> None:
        # Only fill missing languages: a known-good text (e.g. Kahiye's own English) is never
        # replaced by a back-translation.
        targets = self.listener_languages() - set(turn.translations)
        try:
            turn.translations.update(await self.translator.to_many(turn.original, turn.lang, targets))
        except (KeyNotSet, ProviderError) as e:
            log.info("translation unavailable: %s", e)

    # --- thinking (batched: free LLM quotas are small) -----------------------------------

    def is_urgent(self, turn: Turn) -> bool:
        """Turns that need a decision right now rather than at the next batch."""
        text = turn.english or turn.original
        return policy.addresses_kahiye(turn.original) or (turn.role == "doctor" and policy.sounds_like_closing(text))

    def think_due(self, now: float, last_speech_end: float | None) -> bool:
        """Every BATCH_TURNS new turns, or once the room has been quiet for PAUSE_SECONDS."""
        if not self._unthought:
            return False
        if len(self._unthought) >= BATCH_TURNS:
            return True
        return last_speech_end is not None and now - last_speech_end >= PAUSE_SECONDS

    async def think(self, now: float | None = None) -> list[dict]:
        """One brain call covering every turn since the last one. Returns events to broadcast."""
        now = now if now is not None else time.time()
        batch, self._unthought = self._unthought, []
        if not batch:
            return []
        events: list[dict] = []
        decision = Decision()
        checklist_current = False  # did the brain actually read this batch?
        # Live turns stop one short of the cap: the last call is kept for the end-of-call summary,
        # the most valuable output of the consultation.
        if self.brain.ready and self.brain.calls < self.max_llm_calls - 1:
            try:
                decision = await self.brain.think(
                    self.conversation, self.intake, {pid: p.to_public() for pid, p in self.participants.items()}
                )
                checklist_current = True
            except (KeyNotSet, ProviderError) as e:
                events.append({"type": "notice", "text": str(e)})
        elif self.brain.ready:
            events.append({"type": "notice", "text": "AI request limit reached for this consultation."})
        if apply_update(self.intake, decision.intake_update, self.conversation.ids()):
            events.append(self.intake_event())

        for m in decision.misunderstood:
            self.policy.propose(
                Intervention("reask", m["listener_speaker_id"], m["reask_en"], now, about=m["question_turn"])
            )
        if decision.answer:
            to, said = decision.answer["to_speaker_id"], decision.answer["answer_en"]
            self.policy.propose(Intervention("addressed", to, said, now, batch[-1].id))

        # Closing works even with no LLM at all: the phrase check runs locally.
        def closes(t: Turn) -> bool:
            phrase = policy.sounds_like_closing(t.english or t.original)
            return t.role == "doctor" and (decision.doctor_closing or phrase)

        closing_turn = next((t for t in reversed(batch) if closes(t)), None)
        missing = self.intake.not_yet_asked()
        if closing_turn and missing:
            if checklist_current:
                labels = " and ".join(FIELDS[k].lower() for k in missing[:2])
                message = f"Doctor, we haven't asked about the {labels} yet."
                self.policy.propose(Intervention("missing", closing_turn.speaker_id, message, now, about=missing[0]))
            elif {"current_medicines", "allergies"} & set(missing):
                # The checklist may be stale (AI down or no key), so don't claim what wasn't asked:
                # ask about the two items most often skipped, which the doctor can confirm in a word.
                message = "Doctor, before you finish: have the patient's current medicines and allergies been asked?"
                self.policy.propose(Intervention("missing", closing_turn.speaker_id, message, now, about="meds_check"))
        return events

    def intake_event(self) -> dict:
        return {"type": "intake", "intake": self.intake.to_public()}

    # --- speaking -----------------------------------------------------------------------

    def next_intervention(self, now: float, speaking: bool, last_speech_end: float | None) -> Intervention | None:
        # Drop anything addressed to someone who has left the call.
        self.policy.pending = [p for p in self.policy.pending if p.to_speaker in self.participants]
        return self.policy.next(now, speaking, last_speech_end)

    async def say(self, item: Intervention, at: float | None = None) -> tuple[str, str, dict]:
        """Turn an intervention into (language, text to speak, turn event). Kahiye's own lines go
        into the shared timeline too, so everyone sees what it said in their language."""
        target = self.participants.get(item.to_speaker)
        lang = target.lang if target else "en"
        if lang in self.registry:  # e.g. Bhojpuri listener without Bhashini keys -> Hindi
            lang = routing.tts_language(self.registry.get(lang), self.registry, self.bhashini_ready).code
        text = item.message_en
        if lang != "en":
            try:
                text = await self.translator.translate(item.message_en, "en", lang)
            except (KeyNotSet, ProviderError):
                lang = "en"
        turn = self.conversation.add(
            speaker_id=KAHIYE_ID, speaker_name="Kahiye", role="kahiye", lang=lang, text=text, at=at
        )
        if lang != "en":
            turn.translations["en"] = item.message_en
        await self._translate(turn)
        return lang, text, {"type": "turn", "turn": turn.to_public(), "intervention": item.kind}

    # --- after the call -----------------------------------------------------------------

    async def summary(self) -> dict:
        patient = next((p for p in self.participants.values() if p.role == "patient"), None)
        family_lang = patient.lang if patient else "hi"
        result = {"type": "summary", "intake": self.intake.to_public(), "doctor_summary": [], "family_note": None}
        if not self.brain.ready:
            result["error"] = "LLM key not set (configure the selected Gemini or Groq provider)."
            return result
        if self.brain.calls >= self.max_llm_calls:
            result["error"] = "AI request limit reached. The transcript and intake checklist are still available."
            return result
        try:
            data = await self.brain.summarize(self.conversation, self.intake)
        except (KeyNotSet, ProviderError) as e:
            result["error"] = str(e)
            return result
        result["doctor_summary"] = data.get("doctor_summary", [])
        note_en = data.get("family_note_en", "")
        if not result["doctor_summary"] and not note_en:
            result["error"] = "No summary could be generated. The transcript and intake checklist are still available."
            return result
        note = note_en
        if note_en and family_lang != "en":
            try:
                note = await self.translator.translate(note_en, "en", family_lang)
            except (KeyNotSet, ProviderError):
                family_lang = "en"
        result["family_note"] = {"lang": family_lang, "text": note, "english": note_en}
        return result
