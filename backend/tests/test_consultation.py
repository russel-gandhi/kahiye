from kahiye.brain import Decision
from kahiye.consultation import Consultation
from kahiye.languages import registry
from kahiye.translator import Translator


class FakeSarvam:
    async def translate(self, text, src_code, dst_code, *, mayura):
        return f"[{dst_code}] {text}"


class FakeBhashini:
    async def translate(self, text, src, dst):
        return f"[{dst}] {text}"


class FakeBrain:
    def __init__(self, decision: Decision | None = None, ready: bool = True):
        self.decision = decision or Decision()
        self.ready = ready

    async def think(self, conversation, intake, participants):
        return self.decision

    async def summarize(self, conversation, intake):
        return {"doctor_summary": [{"point": "Chest pain 3 days", "evidence": ["L2"]}], "family_note_en": "Rest."}


def make(brain=None) -> Consultation:
    c = Consultation(registry(), Translator(registry(), FakeSarvam(), FakeBhashini()), brain or FakeBrain(), 0)
    c.join("d", "Dr Rao", "doctor", "en")
    c.join("p", "Sunita", "patient", "bho")
    c.join("s", "Ravi", "family", "hi")
    return c


async def test_turn_is_translated_for_every_listener():
    c = make()
    event, turn = await c.hear("p", "तीन दिन से", at=4)
    assert event["type"] == "turn"
    assert turn.original == "तीन दिन से" and turn.lang == "bho"
    assert turn.translations == {"en": "[en] तीन दिन से", "hi": "[hi] तीन दिन से"}


async def test_auto_detect_updates_speaker_language():
    c = make()
    _, turn = await c.hear("s", "ನಮಸ್ಕಾರ", detected_lang="kn")
    assert turn.lang == "kn" and c.participants["s"].lang == "kn"


async def test_unknown_speaker_or_empty_text_is_ignored():
    c = make()
    assert await c.hear("ghost", "hi") == (None, None)
    assert await c.hear("d", "   ") == (None, None)


async def test_brain_update_fills_intake_and_emits_event():
    c = make(FakeBrain(Decision(intake_update={"duration": {"value": "3 days", "evidence": ["L1"]}})))
    _, turn = await c.hear("p", "तीन दिन से")
    events = await c.think(turn, now=5)
    assert events[0]["type"] == "intake"
    assert c.intake.items["duration"].value == "3 days"


async def test_doctor_closing_with_missing_items_queues_a_reminder_in_doctors_language():
    c = make()
    _, turn = await c.hear("d", "Okay, take care")
    await c.think(turn, now=10)
    item = c.next_intervention(now=12, speaking=False, last_speech_end=10)
    assert item.kind == "missing" and item.to_speaker == "d"
    lang, text, event = await c.say(item)
    assert lang == "en" and "main complaint" in text
    assert event["turn"]["role"] == "kahiye" and event["intervention"] == "missing"


async def test_reask_is_spoken_in_the_listeners_language():
    reask = {"question_turn": "L1", "listener_speaker_id": "s", "reask_en": "Any medicines?"}
    decision = Decision(misunderstood=[reask])
    c = make(FakeBrain(decision))
    _, turn = await c.hear("d", "Is she on any medication?")
    await c.think(turn, now=1)
    item = c.next_intervention(now=4, speaking=False, last_speech_end=1)
    lang, text, event = await c.say(item)
    assert lang == "hi" and text == "[hi-IN] Any medicines?"
    assert event["turn"]["translations"]["en"] == "Any medicines?"


async def test_no_brain_key_still_runs_the_closing_heuristic():
    c = make(FakeBrain(ready=False))
    _, turn = await c.hear("d", "That's all, get well soon")
    await c.think(turn, now=1)
    assert c.policy.pending and c.policy.pending[0].kind == "missing"


async def test_summary_translates_family_note_to_patient_language():
    c = make()
    await c.hear("p", "दरद बा")
    out = await c.summary()
    assert out["family_note"] == {"lang": "bho", "text": "[bho] Rest.", "english": "Rest."}
    assert out["doctor_summary"][0]["evidence"] == ["L2"]


def test_auto_language_starts_as_hindi_and_is_flagged():
    c = make()
    c.join("x", "", "health_worker", "auto")
    assert c.participants["x"].lang == "hi" and c.participants["x"].auto
    assert c.participants["x"].name == "Health Worker"


async def test_bhojpuri_listener_hears_hindi_without_bhashini_keys():
    reask = {"question_turn": "L1", "listener_speaker_id": "p", "reask_en": "Where is the pain?"}
    c = make(FakeBrain(Decision(misunderstood=[reask])))  # bhashini_ready defaults to False
    _, turn = await c.hear("d", "Where does it hurt?")
    await c.think(turn, now=1)
    lang, text, _ = await c.say(c.next_intervention(now=4, speaking=False, last_speech_end=1))
    assert lang == "hi" and text == "[hi-IN] Where is the pain?"


async def test_summary_without_key_reports_it():
    out = await make(FakeBrain(ready=False)).summary()
    assert out["error"] == "Anthropic key not set"
