import json

import pytest

from kahiye.brain import Brain, build_user_message, parse_decision
from kahiye.conversation import Conversation
from kahiye.intake import Intake
from kahiye.providers import KeyNotSet

SPEAKERS = {"d", "p"}


def test_parse_valid_decision():
    text = json.dumps(
        {
            "intake_updates": [{"field": "duration", "value": "3 days", "evidence": ["L2"]}],
            "misunderstood": [{"question_turn": "L3", "listener_speaker_id": "p", "reask_en": "Do you take medicine?"}],
            "doctor_closing": True,
            "answer": {"to_speaker_id": "d", "answer_en": "She said three days."},
        }
    )
    d = parse_decision(text, SPEAKERS)
    assert d.intake_update == {"duration": {"value": "3 days", "evidence": ["L2"]}}
    assert d.misunderstood[0]["reask_en"] == "Do you take medicine?"
    assert d.doctor_closing is True
    assert d.answer["to_speaker_id"] == "d"


def test_parse_drops_unknown_speakers_and_fields():
    text = json.dumps(
        {
            "intake_updates": [{"field": "blood_type", "value": "O+", "evidence": ["L1"]}],
            "misunderstood": [{"question_turn": "L1", "listener_speaker_id": "ghost", "reask_en": "x"}],
            "doctor_closing": False,
            "answer": {"to_speaker_id": "ghost", "answer_en": "x"},
        }
    )
    d = parse_decision(text, SPEAKERS)
    assert d.intake_update == {} and d.misunderstood == [] and d.answer is None


@pytest.mark.parametrize("text", ["", "not json", "[]", "null"])
def test_parse_garbage_is_an_empty_decision(text):
    d = parse_decision(text, SPEAKERS)
    assert d.intake_update == {} and d.misunderstood == [] and not d.doctor_closing and d.answer is None


def test_user_message_includes_people_checklist_and_turns():
    c = Conversation(started_at=0)
    c.add(speaker_id="d", speaker_name="Dr Rao", role="doctor", lang="en", text="Any allergies?", at=3)
    msg = build_user_message(c, Intake(), {"d": {"name": "Dr Rao", "role": "doctor", "lang": "en"}})
    assert "speaker_id d: Dr Rao, doctor, speaks en" in msg
    assert '"allergies"' in msg
    assert "[L1 00:03 Doctor Dr Rao | spoke en] Any allergies?" in msg


async def test_brain_without_llm_says_key_not_set():
    brain = Brain(None)
    assert not brain.ready
    with pytest.raises(KeyNotSet):
        await brain.think(Conversation(), Intake(), {})


class FakeLLM:
    name = "fake"

    def __init__(self, reply: str):
        self.reply = reply
        self.calls = []

    async def complete_json(self, system, user, schema, max_tokens):
        self.calls.append(schema)
        return self.reply


async def test_brain_counts_calls_and_passes_the_schema():
    llm = FakeLLM(json.dumps({"intake_updates": [], "misunderstood": [], "doctor_closing": False, "answer": None}))
    brain = Brain(llm)
    await brain.think(Conversation(), Intake(), {})
    assert brain.calls == 1
    assert llm.calls[0]["required"] == ["intake_updates", "misunderstood", "doctor_closing", "answer"]


def test_make_llm_needs_the_selected_providers_key():
    from kahiye.llm import GeminiLLM, GroqLLM, make_llm

    assert make_llm("gemini", "", "m", "groq-key", "g") is None  # gemini selected, no gemini key
    assert isinstance(make_llm("gemini", "k", "gemini-3.5-flash-lite", "", ""), GeminiLLM)
    assert isinstance(make_llm("groq", "", "", "k", "openai/gpt-oss-120b"), GroqLLM)


async def test_gemini_failure_returns_empty_instead_of_raising():
    from kahiye.llm import GeminiLLM

    llm = GeminiLLM("not-a-real-key", "gemini-3.5-flash-lite")

    async def boom(**kwargs):
        raise ConnectionError("offline")

    llm._client.aio.models.generate_content = boom  # type: ignore[method-assign]
    assert await llm.complete_json("s", "u", {"type": "object"}, 100) == ""


async def test_empty_provider_response_is_not_treated_as_a_success():
    from kahiye.providers import ProviderError

    with pytest.raises(ProviderError, match="AI unavailable"):
        await Brain(FakeLLM("")).think(Conversation(), Intake(), {})


@pytest.mark.parametrize("reply", ["[]", "null", '{"doctor_summary": null}', "not json"])
async def test_malformed_summary_is_reported(reply):
    from kahiye.providers import ProviderError

    with pytest.raises(ProviderError, match="invalid summary"):
        await Brain(FakeLLM(reply)).summarize(Conversation(), Intake())


async def test_summary_removes_unknown_evidence_and_malformed_points():
    c = Conversation()
    c.add(speaker_id="p", speaker_name="Patient", role="patient", lang="en", text="Knee pain")
    reply = json.dumps(
        {
            "doctor_summary": [
                {"point": "Knee pain", "evidence": ["L1", "L999"]},
                {"point": "Invented", "evidence": ["L999"]},
                None,
                {"point": 42, "evidence": ["L1"]},
            ],
            "family_note_en": None,
        }
    )
    out = await Brain(FakeLLM(reply)).summarize(c, Intake())
    assert out == {"doctor_summary": [{"point": "Knee pain", "evidence": ["L1"]}], "family_note_en": ""}


def test_reask_without_a_question_reference_is_discarded():
    out = parse_decision(json.dumps({"misunderstood": [{"listener_speaker_id": "p", "reask_en": "Hello"}]}), SPEAKERS)
    assert out.misunderstood == []


async def test_fallback_llm_uses_the_other_provider_when_the_first_returns_nothing():
    from kahiye.llm import FallbackLLM, GeminiLLM, make_llm

    class Stub:
        def __init__(self, name, reply):
            self.name, self.reply, self.calls = name, reply, 0

        async def complete_json(self, system, user, schema, max_tokens):
            self.calls += 1
            return self.reply

    down, up = Stub("gemini", ""), Stub("groq", '{"ok": true}')
    assert await FallbackLLM(down, up).complete_json("s", "u", {}, 10) == '{"ok": true}'
    healthy, spare = Stub("gemini", '{"a": 1}'), Stub("groq", "x")
    assert await FallbackLLM(healthy, spare).complete_json("s", "u", {}, 10) == '{"a": 1}' and spare.calls == 0
    assert isinstance(make_llm("gemini", "k", "m", "groq-key", "g"), FallbackLLM)
    assert isinstance(make_llm("gemini", "k", "m", "", "g"), GeminiLLM)
