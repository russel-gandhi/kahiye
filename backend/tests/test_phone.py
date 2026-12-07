import json

from kahiye.brain import Decision
from kahiye.consultation import Consultation
from kahiye.languages import registry
from kahiye.llm_translator import LLMTranslator
from kahiye.phone import relay
from kahiye.phone.session import NPC_PID, PhoneConsult


class FakeTranslator:
    """Marks every translation with its target, e.g. "[hi] Hello"."""

    async def translate(self, text, src, dst):
        return text if src == dst else f"[{dst}] {text}"

    async def to_many(self, text, src, targets):
        return {t: f"[{t}] {text}" for t in targets if t != src}


class FakeBrain:
    def __init__(self, decision=None):
        self.decision = decision or Decision()
        self.ready = True
        self.calls = 0

    async def think(self, conversation, intake, participants):
        self.calls += 1
        return self.decision

    async def summarize(self, conversation, intake):
        return {"doctor_summary": [{"point": "Chest pain 3 days", "evidence": ["L1"]}], "family_note_en": "Rest."}


class FakeNPC:
    def __init__(self, line="हाँ, तीन दिन से दर्द है।"):
        self.line = line

    async def respond(self, conversation):
        return self.line


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


class Leg:
    def __init__(self):
        self.sent: list[dict] = []

    async def send(self, msg):
        self.sent.append(msg)

    @property
    def spoken(self):
        return [m["token"] for m in self.sent if m["type"] == "text"]


def make(npc=None, brain=None, clock=None, max_seconds=None):
    consult = Consultation(registry(), FakeTranslator(), brain or FakeBrain(), started_at=0)
    return PhoneConsult("C1", consult, npc=npc, clock=clock or Clock(), max_seconds=max_seconds)


async def joined(pc, *people):
    legs = {}
    for pid, name, role, lang in people:
        pc.add(pid, name, role, lang)
        legs[pid] = Leg()
        await pc.attach(pid, legs[pid].send)
    return legs


DOCTOR = ("d", "Dr Rao", "doctor", "en")
PATIENT = ("p", "Sunita", "patient", "hi")
SON = ("s", "Ravi", "family", "hi")


async def test_a_line_is_spoken_on_every_other_leg_in_its_language_and_named_once():
    pc = make()
    legs = await joined(pc, DOCTOR, PATIENT, SON)
    await pc.on_message("d", {"type": "prompt", "voicePrompt": "When did the pain start?", "last": True})
    await pc.on_message("d", {"type": "prompt", "voicePrompt": "Is it worse on stairs?", "last": True})
    assert legs["p"].spoken == ["Dr Rao: [hi] When did the pain start?", "[hi] Is it worse on stairs?"]
    assert legs["s"].spoken[0] == "Dr Rao: [hi] When did the pain start?"
    assert legs["d"].spoken == []  # nobody hears themselves back


async def test_partial_prompts_mean_someone_is_speaking_and_are_not_relayed():
    pc = make()
    legs = await joined(pc, DOCTOR, PATIENT)
    await pc.on_message("p", {"type": "prompt", "voicePrompt": "तीन", "last": False})
    assert pc.speaking == {"p"} and legs["d"].spoken == []
    await pc.on_message("p", {"type": "prompt", "voicePrompt": "तीन दिन से", "last": True})
    assert pc.speaking == set() and legs["d"].spoken == ["Sunita: [en] तीन दिन से"]


async def test_bhojpuri_speaker_gets_hindi_on_the_phone():
    pc = make()
    await joined(pc, ("p", "Sunita", "patient", "bho"))
    assert pc.consult.participants["p"].lang == "hi"


async def test_doctor_closing_with_unasked_items_makes_kahiye_speak_up_on_every_leg():
    clock = Clock()
    pc = make(clock=clock)
    legs = await joined(pc, DOCTOR, PATIENT)
    await pc.on_message("d", {"type": "prompt", "voicePrompt": "Okay, take care", "last": True})
    clock.t += 2  # quiet long enough for Kahiye to speak
    await pc.tick()
    doctor_heard = legs["d"].spoken[-1]
    assert doctor_heard.startswith("Kahiye: Doctor, we haven't asked about the")
    assert legs["p"].spoken[-1].startswith("Kahiye: [hi] Doctor, we haven't asked")


async def test_kahiye_waits_while_someone_is_mid_sentence():
    clock = Clock()
    pc = make(clock=clock)
    legs = await joined(pc, DOCTOR, PATIENT)
    await pc.on_message("d", {"type": "prompt", "voicePrompt": "Okay, take care", "last": True})
    await pc.on_message("p", {"type": "prompt", "voicePrompt": "एक", "last": False})  # patient starts talking
    clock.t += 5
    await pc.tick()
    assert not any(s.startswith("Kahiye") for s in legs["d"].spoken)


async def test_relay_latency_is_measured_and_broadcast():
    pc = make()
    events = []

    async def sink(e):
        events.append(e)

    pc.sinks.add(sink)
    await joined(pc, DOCTOR, PATIENT)
    await pc.on_message("d", {"type": "prompt", "voicePrompt": "Hello", "last": True})
    assert pc.metrics == [{"turn": "L1", "ms": 0}]
    assert {"type": "metric", "turn": "L1", "ms": 0} in events


async def test_simulated_patient_answers_the_doctor_in_hindi_and_the_doctor_hears_english():
    pc = make(npc=FakeNPC())
    legs = await joined(pc, DOCTOR)
    await pc.heard("d", "What's wrong?", 1000.0)
    await pc._npc_reply()
    npc_turn = pc.consult.conversation.turns[-1]
    assert npc_turn.speaker_id == NPC_PID and npc_turn.lang == "hi"
    assert legs["d"].spoken[-1] == "Sunita Devi: [en] हाँ, तीन दिन से दर्द है।"


async def test_last_leg_hanging_up_ends_the_call_with_a_summary():
    pc = make()
    legs = await joined(pc, DOCTOR, PATIENT)
    await pc.detach("p")
    assert not pc.ended
    await pc.detach("d")
    assert pc.ended and pc.summary["doctor_summary"][0]["point"] == "Chest pain 3 days"
    assert legs["d"].sent == []  # the doctor's leg was already gone


async def test_demo_time_limit_says_goodbye_and_ends_every_leg():
    clock = Clock()
    pc = make(clock=clock, max_seconds=300)
    legs = await joined(pc, DOCTOR)
    clock.t += 301
    await pc.tick()
    assert pc.ended
    assert legs["d"].sent[-2]["token"].startswith("Thank you. This demo call is ending")
    assert legs["d"].sent[-1] == {"type": "end", "handoffData": "consultation ended"}


def test_twiml_opens_conversation_relay_with_language_and_escaped_greeting():
    from xml.etree import ElementTree

    greeting = 'नमस्ते & "hi" <b>'
    root = ElementTree.fromstring(relay.connect_twiml("wss://x/twilio/relay/C1/p", "hi-IN", greeting))
    cr = root.find("./Connect/ConversationRelay")
    assert cr.get("url") == "wss://x/twilio/relay/C1/p" and cr.get("language") == "hi-IN"
    assert cr.get("partialPrompts") == "true"
    assert cr.get("welcomeGreeting") == greeting  # special characters survive the round trip


def test_phone_languages():
    reg = registry()
    assert reg.phone_language("bho").code == "hi"  # no Bhojpuri on ConversationRelay
    assert reg.phone_language("en").code_for("twilio") == "en-IN"
    assert reg.phone_language("gu") is None  # not verified on ConversationRelay yet
    assert "gu" not in {lang.code for lang in reg.phone_languages()}


class FakeLLM:
    def __init__(self, reply):
        self.reply = reply
        self.user = ""

    async def complete_json(self, system, user, schema, max_tokens):
        self.user = user
        return self.reply


async def test_llm_translator_translates_into_every_target_in_one_call():
    llm = FakeLLM(json.dumps({"hi": "नमस्ते", "kn": "ನಮಸ್ಕಾರ"}))
    t = LLMTranslator(registry(), llm)
    assert await t.to_many("Hello", "en", {"hi", "kn", "en"}) == {"hi": "नमस्ते", "kn": "ನಮಸ್ಕಾರ"}
    assert t.calls == 1 and "Hindi" in llm.user and "Kannada" in llm.user


async def test_llm_translator_survives_bad_output():
    t = LLMTranslator(registry(), FakeLLM("not json"))
    assert await t.to_many("Hello", "en", {"hi"}) == {}


class SlowNPC:
    """Answers with the doctor's latest question, slowly, like a real LLM call."""

    def __init__(self):
        import asyncio

        self.gate = asyncio.Event()

    async def respond(self, conversation):
        asked = [t for t in conversation.turns if t.role == "doctor"][-1].original
        await self.gate.wait()
        return f"answer to: {asked}"


async def test_simulated_patient_never_answers_a_question_the_doctor_has_moved_past():
    # Repro: in the live sim Sunita answered an old question after the doctor had said goodbye.
    import asyncio

    npc = SlowNPC()
    pc = make(npc=npc)
    legs = await joined(pc, DOCTOR)
    await pc.heard("d", "What brings you here?", 1000.0)  # starts her first answer...
    await asyncio.sleep(0.5)
    await pc.heard("d", "Okay, take care.", 1001.0)  # ...but the doctor moves on before it's ready
    await asyncio.sleep(0.5)
    npc.gate.set()
    await asyncio.gather(*list(pc._tasks))
    spoken = [s for s in legs["d"].spoken if "answer to" in s]
    assert spoken == ["Sunita Devi: [en] answer to: Okay, take care."]
