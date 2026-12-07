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
        self.calls = 0

    async def think(self, conversation, intake, participants):
        self.calls += 1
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
    events = await c.think(now=5)
    assert events[0]["type"] == "intake"
    assert c.intake.items["duration"].value == "3 days"


async def test_doctor_closing_with_missing_items_queues_a_reminder_in_doctors_language():
    c = make()
    _, turn = await c.hear("d", "Okay, take care")
    await c.think(now=10)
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
    await c.think(now=1)
    item = c.next_intervention(now=4, speaking=False, last_speech_end=1)
    lang, text, event = await c.say(item)
    assert lang == "hi" and text == "[hi-IN] Any medicines?"
    assert event["turn"]["translations"]["en"] == "Any medicines?"


async def test_no_brain_key_still_runs_the_closing_heuristic():
    c = make(FakeBrain(ready=False))
    _, turn = await c.hear("d", "That's all, get well soon")
    await c.think(now=1)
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
    await c.think(now=1)
    lang, text, _ = await c.say(c.next_intervention(now=4, speaking=False, last_speech_end=1))
    assert lang == "hi" and text == "[hi-IN] Where is the pain?"


async def test_brain_is_batched_every_three_turns():
    brain = FakeBrain()
    c = make(brain)
    await c.hear("d", "Hello")
    await c.hear("p", "नमस्ते")
    assert not c.think_due(now=100, last_speech_end=99.5)  # 2 turns, room not quiet long enough
    await c.hear("s", "नमस्ते डॉक्टर")
    assert c.think_due(now=100, last_speech_end=99.5)  # third turn
    await c.think(now=100)
    assert brain.calls == 1 and not c.think_due(now=200, last_speech_end=100)


async def test_brain_runs_after_a_pause_with_fewer_turns():
    c = make()
    await c.hear("d", "Any fever?")
    assert not c.think_due(now=10, last_speech_end=8)
    assert c.think_due(now=13, last_speech_end=8)  # 5 s of quiet


async def test_wake_word_and_closing_are_urgent():
    c = make()
    _, t1 = await c.hear("d", "Kahiye, what did she say about the fever?")
    _, t2 = await c.hear("d", "Okay, take care")
    _, t3 = await c.hear("p", "दरद बा")
    assert c.is_urgent(t1) and c.is_urgent(t2) and not c.is_urgent(t3)


async def test_llm_call_cap_protects_free_quota():
    brain = FakeBrain()
    c = make(brain)
    c.max_llm_calls = 3
    for i in range(5):
        await c.hear("d", f"question {i}")
        await c.think(now=i)
    assert brain.calls == 2  # cap 3, one call held back for the summary


async def test_summary_still_runs_after_live_calls_hit_the_cap():
    class CountingBrain(FakeBrain):
        async def summarize(self, conversation, intake):
            self.calls += 1
            return await super().summarize(conversation, intake)

    brain = CountingBrain()
    c = make(brain)
    c.max_llm_calls = 3
    for i in range(5):
        await c.hear("p", f"दरद बा {i}")
        await c.think(now=i)
    out = await c.summary()
    assert "error" not in out and out["doctor_summary"]
    assert brain.calls == 3


async def test_summary_without_key_reports_it():
    out = await make(FakeBrain(ready=False)).summary()
    assert "LLM key not set" in out["error"]


async def test_provider_failure_is_visible_and_closing_reminder_still_works():
    from kahiye.providers import ProviderError

    class BrokenBrain(FakeBrain):
        async def think(self, *args):
            raise ProviderError("AI unavailable")

    c = make(BrokenBrain())
    await c.hear("d", "Okay, take care")
    events = await c.think(now=1)
    assert events == [{"type": "notice", "text": "AI unavailable"}]
    assert c.policy.pending[0].kind == "missing"


async def test_summary_respects_request_limit():
    brain = FakeBrain()
    brain.calls = 2
    c = make(brain)
    c.max_llm_calls = 2
    out = await c.summary()
    assert "limit reached" in out["error"]
    assert out["doctor_summary"] == [] and out["family_note"] is None


async def test_empty_or_failed_summary_is_reported():
    from kahiye.providers import ProviderError

    class EmptyBrain(FakeBrain):
        async def summarize(self, *args):
            return {"doctor_summary": [], "family_note_en": ""}

    class BrokenBrain(FakeBrain):
        async def summarize(self, *args):
            raise ProviderError("AI unavailable")

    assert "No summary" in (await make(EmptyBrain()).summary())["error"]
    assert "AI unavailable" in (await make(BrokenBrain()).summary())["error"]


class FailingBrain(FakeBrain):
    async def think(self, conversation, intake, participants):
        from kahiye.providers import ProviderError

        self.calls += 1
        raise ProviderError("AI unavailable")


async def test_when_the_brain_failed_kahiye_asks_instead_of_claiming_what_was_not_asked():
    # Repro: Gemini 503'd, the checklist stayed empty, and Kahiye told the doctor "we haven't asked
    # about the main complaint and duration", right after the patient had described both.
    c = make(FailingBrain())
    await c.hear("p", "तीन दिन से छाती में दरद बा")
    await c.hear("d", "Okay, take care")
    await c.think(now=10)
    item = c.next_intervention(now=12, speaking=False, last_speech_end=10)
    assert item is not None and item.kind == "missing"
    assert "main complaint" not in item.message_en.lower()
    expected = "Doctor, before you finish: have the patient's current medicines and allergies been asked?"
    assert item.message_en == expected


async def test_without_any_llm_the_closing_check_still_asks_about_medicines_and_allergies():
    c = make(FakeBrain(ready=False))
    await c.hear("d", "Okay, take care")
    await c.think(now=10)
    item = c.next_intervention(now=12, speaking=False, last_speech_end=10)
    assert item.message_en.startswith("Doctor, before you finish: have the patient's current medicines")
