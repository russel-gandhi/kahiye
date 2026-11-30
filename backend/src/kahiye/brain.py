"""Kahiye's reasoning: one LLM call per batch of turns (Gemini by default, see llm.py).

The LLM reads the English view of the conversation plus the current checklist and returns typed
JSON (structured output). This module only proposes. intake.apply_update and policy.Policy
decide what actually happens, so a bad reply can't do damage.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field

from .conversation import Conversation
from .intake import FIELDS, Intake
from .llm import LLM
from .providers import KeyNotSet

log = logging.getLogger("kahiye.brain")

SYSTEM = """You are Kahiye, an AI participant in an Indian medical teleconsultation. The people on the \
call (doctor, health worker, patient, family) may speak different languages; you see every turn in \
English, with the original text when it was spoken in another language.

Your job on each new turn:
1. Update the intake checklist from what was actually said. Every value must cite the turn ids \
(like "L4") where it was said. Only use what the patient, family or health worker stated; never \
infer, guess or add medical facts.
2. Spot a question that clearly did not reach its listener (they answered something else, said they \
didn't understand, or replied in confusion). Give the question again as one short, simple English \
sentence to be re-asked in their language.
3. Notice if the doctor is wrapping up the consultation.
4. If someone addressed you by name ("Kahiye, ..."), answer them briefly and factually from the \
conversation only.

Hard rules: never diagnose, never suggest a medicine, test or dose. If asked for one, answer \
"That's for the doctor to decide." Keep every sentence you write short and plain. If nothing \
applies, return empty lists and nulls."""

FIELD_KEYS = list(FIELDS)

DECISION_SCHEMA = {
    "type": "object",
    "properties": {
        "intake_updates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "field": {"type": "string", "enum": FIELD_KEYS},
                    "value": {"type": "string"},
                    "evidence": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["field", "value", "evidence"],
                "additionalProperties": False,
            },
        },
        "misunderstood": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question_turn": {"type": "string"},
                    "listener_speaker_id": {"type": "string"},
                    "reask_en": {"type": "string"},
                },
                "required": ["question_turn", "listener_speaker_id", "reask_en"],
                "additionalProperties": False,
            },
        },
        "doctor_closing": {"type": "boolean"},
        "answer": {
            "anyOf": [
                {"type": "null"},
                {
                    "type": "object",
                    "properties": {
                        "to_speaker_id": {"type": "string"},
                        "answer_en": {"type": "string"},
                    },
                    "required": ["to_speaker_id", "answer_en"],
                    "additionalProperties": False,
                },
            ]
        },
    },
    "required": ["intake_updates", "misunderstood", "doctor_closing", "answer"],
    "additionalProperties": False,
}


@dataclass
class Decision:
    intake_update: dict = field(default_factory=dict)  # shape intake.apply_update expects
    misunderstood: list[dict] = field(default_factory=list)
    doctor_closing: bool = False
    answer: dict | None = None


def parse_decision(text: str, speaker_ids: set[str]) -> Decision:
    """Turn the LLM's JSON into a Decision, dropping anything that doesn't check out."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return Decision()
    if not isinstance(data, dict):
        return Decision()
    update = {}
    for item in data.get("intake_updates") or []:
        if isinstance(item, dict) and item.get("field") in FIELDS:
            update[item["field"]] = {"value": item.get("value"), "evidence": item.get("evidence")}
    misunderstood = [
        m
        for m in data.get("misunderstood") or []
        if isinstance(m, dict)
        and m.get("listener_speaker_id") in speaker_ids
        and isinstance(m.get("question_turn"), str)
        and isinstance(m.get("reask_en"), str)
        and m["reask_en"].strip()
    ]
    answer = data.get("answer")
    if not (isinstance(answer, dict) and answer.get("to_speaker_id") in speaker_ids and answer.get("answer_en")):
        answer = None
    return Decision(update, misunderstood, bool(data.get("doctor_closing")), answer)


def build_user_message(conversation: Conversation, intake: Intake, participants: dict[str, dict]) -> str:
    people = "\n".join(
        f"- speaker_id {pid}: {p['name']}, {p['role']}, speaks {p['lang']}" for pid, p in participants.items()
    )
    checklist = json.dumps(
        {k: {"value": v.value, "evidence": v.evidence} for k, v in intake.items.items()}, ensure_ascii=False
    )
    return (
        f"Participants:\n{people}\n\n"
        f"Current checklist:\n{checklist}\n\n"
        f"Conversation so far (newest last):\n{conversation.render_for_llm(last=60)}\n\n"
        "Decide based on the turns since your last decision (the newest ones)."
    )


class Brain:
    """Provider-agnostic: takes any LLM from llm.py (or None when no key is set)."""

    def __init__(self, llm: LLM | None):
        self._llm = llm
        self.calls = 0  # how many LLM requests this consultation used (free-tier quotas are small)

    @property
    def ready(self) -> bool:
        return self._llm is not None

    async def _ask(self, system: str, user: str, schema: dict, max_tokens: int) -> str:
        if self._llm is None:
            raise KeyNotSet("LLM")
        self.calls += 1
        try:
            text = await asyncio.wait_for(self._llm.complete_json(system, user, schema, max_tokens), timeout=30)
        except Exception as e:
            # Do not log SDK exception bodies, which can contain credentials or transcript text.
            log.warning("LLM request failed: %s", type(e).__name__)
            text = ""
        if not text:
            from .providers import ProviderError

            raise ProviderError("AI unavailable. Check the provider connection, model and quota.")
        return text

    async def think(self, conversation: Conversation, intake: Intake, participants: dict[str, dict]) -> Decision:
        """One call covering every turn since the last call (calls are batched, see consultation.py)."""
        text = await self._ask(SYSTEM, build_user_message(conversation, intake, participants), DECISION_SCHEMA, 2000)
        return parse_decision(text, set(participants))

    async def summarize(self, conversation: Conversation, intake: Intake) -> dict:
        """After the call: a doctor summary citing turns, and plain next steps for the family."""
        schema = {
            "type": "object",
            "properties": {
                "doctor_summary": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "point": {"type": "string"},
                            "evidence": {"type": "array", "items": {"type": "string"}},
                        },
                        "required": ["point", "evidence"],
                        "additionalProperties": False,
                    },
                },
                "family_note_en": {"type": "string"},
            },
            "required": ["doctor_summary", "family_note_en"],
            "additionalProperties": False,
        }
        user = (
            f"The consultation has ended.\n\n{conversation.render_for_llm()}\n\n"
            f"Checklist: {json.dumps({k: v.value for k, v in intake.items.items()}, ensure_ascii=False)}\n\n"
            "Write (1) at most 5 short summary points for the doctor, each citing turn ids, and "
            "(2) a short note for the family in plain English (it will be translated): only the next "
            "steps the doctor actually said. No new medical advice."
        )
        text = await self._ask(SYSTEM, user, schema, 4000)
        from .providers import ProviderError

        try:
            data = json.loads(text)
        except (TypeError, ValueError) as e:
            raise ProviderError("The AI returned an invalid summary. Please retry.") from e
        if not isinstance(data, dict) or not isinstance(data.get("doctor_summary"), list):
            raise ProviderError("The AI returned an invalid summary. Please retry.")
        valid = conversation.ids()
        points = []
        for p in data["doctor_summary"]:
            if not isinstance(p, dict) or not isinstance(p.get("point"), str):
                continue
            evidence = p.get("evidence")
            if not isinstance(evidence, list):
                continue
            evidence = [e for e in evidence if isinstance(e, str) and e in valid]
            if p["point"].strip() and evidence:
                points.append({"point": p["point"], "evidence": evidence})
        note = data.get("family_note_en")
        return {"doctor_summary": points[:5], "family_note_en": note if isinstance(note, str) else ""}
