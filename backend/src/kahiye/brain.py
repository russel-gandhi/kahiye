"""Kahiye's reasoning, one Claude call per new turn.

Claude reads the English view of the conversation plus the current checklist and returns typed
JSON (structured outputs). This module only proposes. intake.apply_update and policy.Policy
decide what actually happens, so a bad reply can't do damage.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field

import anthropic

from .conversation import Conversation
from .intake import FIELDS, Intake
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
    """Turn Claude's JSON into a Decision, dropping anything that doesn't check out."""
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
        if isinstance(m, dict) and m.get("listener_speaker_id") in speaker_ids and m.get("reask_en")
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
        "Decide for the newest turn."
    )


class Brain:
    def __init__(self, api_key: str, model: str):
        self._client = anthropic.AsyncAnthropic(api_key=api_key) if api_key else None
        self._model = model

    @property
    def ready(self) -> bool:
        return self._client is not None

    async def _ask(self, system: str, user: str, schema: dict | None, effort: str, max_tokens: int) -> str:
        if self._client is None:
            raise KeyNotSet("Anthropic")
        extra = {"output_config": {"effort": effort}}
        if schema:
            extra["output_config"]["format"] = {"type": "json_schema", "schema": schema}
        try:
            response = await self._client.beta.messages.create(
                model=self._model,
                max_tokens=max_tokens,
                # A frozen, cached system prompt: every turn re-sends it.
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": user}],
                # If a safety classifier declines (e.g. a medical phrase misread), the API retries
                # on a fallback model inside the same call instead of failing the turn.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                **extra,
            )
        except anthropic.RateLimitError:
            log.warning("Claude rate limited; skipping this turn")
            return ""
        except anthropic.APIStatusError as e:
            log.warning("Claude error %s; skipping this turn", e.status_code)
            return ""
        except anthropic.APIConnectionError:
            log.warning("Claude unreachable; skipping this turn")
            return ""
        if response.stop_reason == "refusal":
            return ""
        return next((b.text for b in response.content if b.type == "text"), "")

    async def think(self, conversation: Conversation, intake: Intake, participants: dict[str, dict]) -> Decision:
        # Low effort: this runs on every turn of a live call, so latency matters more than depth.
        text = await self._ask(
            SYSTEM, build_user_message(conversation, intake, participants), DECISION_SCHEMA, "low", 4000
        )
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
        text = await self._ask(SYSTEM, user, schema, "medium", 8000)
        try:
            data = json.loads(text)
        except (TypeError, ValueError):
            return {"doctor_summary": [], "family_note_en": ""}
        valid = conversation.ids()
        data["doctor_summary"] = [
            p for p in data.get("doctor_summary", []) if any(e in valid for e in p.get("evidence", []))
        ]
        return data
