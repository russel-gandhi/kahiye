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


async def test_brain_without_key_says_key_not_set():
    brain = Brain("", "claude-opus-5-5")
    assert not brain.ready
    with pytest.raises(KeyNotSet):
        await brain.think(Conversation(), Intake(), {})
