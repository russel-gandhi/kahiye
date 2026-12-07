"""Run a phone consultation end to end without Twilio: legs are fakes that print what each person
would hear, everything else is real (LLM translation, the brain, Kahiye's interventions, the
simulated patient). Uses your configured LLM key.

    cd <repo root>; uv run --project backend python backend/scripts/phone_sim.py
"""

from __future__ import annotations

import asyncio
import sys
import time

from kahiye.brain import Brain
from kahiye.consultation import Consultation
from kahiye.languages import registry
from kahiye.llm_translator import LLMTranslator
from kahiye.phone.npc import SimulatedPatient
from kahiye.phone.session import PhoneConsult
from kahiye.settings import settings

T0 = time.time()


def leg(name: str):
    async def send(msg: dict) -> None:
        if msg["type"] == "text":
            print(f"  [{time.time() - T0:5.1f}s] {name} hears: {msg['token']}")

    return send


async def say(pc: PhoneConsult, pid: str, text: str) -> None:
    print(f"\n[{time.time() - T0:5.1f}s] {pc.consult.participants[pid].name} says: {text}")
    await pc.on_message(pid, {"type": "prompt", "voicePrompt": text, "last": True})
    print(f"  relay took {pc.metrics[-1]['ms']} ms" if pc.metrics else "")


async def settle(pc: PhoneConsult, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        await pc.tick()
        await asyncio.sleep(0.25)


def build(demo: bool) -> PhoneConsult:
    s = settings()
    llm = s.make_llm()
    if llm is None:
        sys.exit("No LLM key configured (GEMINI_API_KEY or GROQ_API_KEY).")
    consult = Consultation(registry(), LLMTranslator(registry(), llm), Brain(llm))
    return PhoneConsult("SIM", consult, npc=SimulatedPatient(llm) if demo else None)


async def multi_party() -> None:
    print("=== Multi-party call: doctor (English), ASHA (Hindi), patient (Bhojpuri -> Hindi on the phone), son (Hindi)")
    pc = build(demo=False)
    for pid, name, role, lang in [
        ("d", "Dr Rao", "doctor", "en"),
        ("a", "Asha", "health_worker", "hi"),
        ("p", "Sunita", "patient", "bho"),
        ("s", "Ravi", "family", "hi"),
    ]:
        pc.add(pid, name, role, lang)
        await pc.attach(pid, leg(name))
    await say(pc, "a", "डॉक्टर साहब, ये सुनीता देवी हैं, 58 साल की। इन्हें सीने में दर्द है।")
    await say(pc, "d", "When did the pain start, and is it worse when she climbs stairs?")
    await say(pc, "p", "तीन दिन से दर्द है। सीढ़ी चढ़ती हूँ तो छाती जकड़ जाती है।")
    await say(pc, "d", "Okay. I'm sending an ECG request to the centre. Take care.")
    await settle(pc, 8)
    items = pc.consult.intake.to_public()["items"]
    print("\nIntake:", {v["label"]: v["value"] for v in items.values() if v["value"]})
    print("Relay latencies (ms):", [m["ms"] for m in pc.metrics])
    pc.ended = True


async def demo() -> None:
    print("\n=== Judge demo: you are the doctor, the patient is simulated")
    pc = build(demo=True)
    pc.add("doctor", "Doctor", "doctor", "en")
    await pc.attach("doctor", leg("Doctor"))
    for line in ["Hello Sunita, what brings you here today?", "How long has it been, and is it worse on the stairs?"]:
        await say(pc, "doctor", line)
        await settle(pc, 6)
    await say(pc, "doctor", "Alright, get an ECG done today. Take care.")
    await settle(pc, 8)
    pc.ended = True


async def main() -> None:
    await multi_party()
    await demo()


asyncio.run(main())
