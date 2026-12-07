"""The simulated patient for judge demo calls.

A judge who rings the number speaks English and has no Hindi-speaking patient to hand. Sunita is an
LLM role-play with fixed facts, so the full flow can be tried alone: she answers in Hindi, Kahiye
interprets, and, like many real patients, she only mentions her medicines and allergies if someone
asks. That gives Kahiye's "we haven't asked" reminder something real to catch.

The call says plainly that she is simulated (relay.DEMO_GREETING).
"""

from __future__ import annotations

import json
import logging

from ..conversation import Conversation
from ..llm import LLM

log = logging.getLogger("kahiye.npc")

NAME = "Sunita Devi"

PERSONA = """You are role-playing Sunita Devi, a 58-year-old woman from a village near Siwan, Bihar, \
on a phone teleconsultation. This is a clearly labelled DEMO: you are a simulated patient, and the \
doctor is a person testing the system.

Facts about you. Reveal each one only when it is asked about, a little at a time:
- Chest pain for three days. It feels tight when you climb stairs. You get breathless. No sweating.
- You take one blood pressure tablet every day (amlodipine). Mention it ONLY if asked about medicines.
- No known drug allergies. Say so ONLY if asked about allergies.
- No diabetes. No earlier heart problems. You live with your son Ravi, who works in another city.

How you speak: simple, spoken Hindi with an occasional Bhojpuri word, one or two short sentences, the \
way a worried village woman talks on the phone. Call the doctor "डॉक्टर साहब". Never give \
medical advice or name a diagnosis. If \
something is unclear, ask for it again in simple words. If the doctor is saying goodbye, thank them \
briefly. Reply only to the doctor's latest line; ignore lines from the interpreter (Kahiye) unless \
they ask you something directly."""

SCHEMA = {
    "type": "object",
    "properties": {
        "reply": {"type": "boolean"},
        "hindi": {"type": "string"},
    },
    "required": ["reply", "hindi"],
    "additionalProperties": False,
}


class SimulatedPatient:
    def __init__(self, llm: LLM | None):
        self._llm = llm

    async def respond(self, conversation: Conversation) -> str | None:
        """Sunita's next line in Hindi, or None if she has nothing to say."""
        if self._llm is None:
            return None
        user = (
            "Conversation so far (English view, with originals):\n"
            f"{conversation.render_for_llm(last=14)}\n\n"
            'Return JSON: "reply" true if Sunita should answer the latest line, and "hindi" with her reply.'
        )
        raw = await self._llm.complete_json(PERSONA, user, SCHEMA, 300)
        try:
            data = json.loads(raw) if raw else {}
        except ValueError:
            log.warning("simulated patient returned non-JSON")
            return None
        text = str(data.get("hindi", "")).strip()
        return text if data.get("reply") and text else None
