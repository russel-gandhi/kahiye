"""Smoke test against the REAL services with the keys in .env. Makes a handful of calls (free tiers).

Run from the repo root:  uv run --directory backend --env-file ../.env python scripts/smoke.py
Prints results only, never keys.
"""

import asyncio
import time

from kahiye.brain import Brain
from kahiye.consultation import Consultation
from kahiye.languages import registry
from kahiye.providers.bhashini import Bhashini
from kahiye.providers.sarvam_text import SarvamText
from kahiye.settings import settings
from kahiye.translator import Translator


async def step(name, coro):
    t = time.perf_counter()
    try:
        result = await coro
        print(f"OK   {name} ({time.perf_counter() - t:.1f}s): {str(result)[:160]}")
        return result
    except Exception as e:  # report and keep going
        print(f"FAIL {name} ({time.perf_counter() - t:.1f}s): {type(e).__name__}: {str(e)[:200]}")


async def main():
    s = settings()
    print("keys:", s.status(), "| llm:", s.llm_provider, s.gemini_model if s.llm_provider == "gemini" else s.groq_model)
    sarvam = SarvamText(s.sarvam_api_key)
    bhashini = Bhashini(s.bhashini_user_id, s.bhashini_api_key, s.bhashini_pipeline_id)
    tr = Translator(registry(), sarvam, bhashini)

    await step("sarvam mayura en->kn", tr.translate("Does the pain get worse when you climb stairs?", "en", "kn"))
    await step("sarvam-translate hi->gu", tr.translate("तीन दिन से सीने में दर्द है।", "hi", "gu"))
    await step("bhashini bho->en", tr.translate("तीन दिन से दरद बा। सीढ़ी चढ़ीले त छाती जकड़ जाला।", "bho", "en"))
    await step("bhashini en->bho", tr.translate("Are you taking any medicines?", "en", "bho"))
    audio = await step("sarvam tts hi (bytes)", sarvam.speak("नमस्ते, मैं कहिए हूँ।", "hi-IN"))
    if audio:
        print("     sarvam wav header:", audio[:4])
    audio = await step("bhashini tts bho (bytes)", bhashini.speak("नमस्ते", "bho"))
    if audio:
        print("     bhashini wav header:", audio[:4])

    # One real brain call on a tiny consultation.
    c = Consultation(registry(), tr, Brain(s.make_llm()), started_at=0, bhashini_ready=s.bhashini_ready)
    c.join("d", "Dr Rao", "doctor", "en")
    c.join("p", "Sunita", "patient", "bho")
    await c.hear("d", "When did the pain start?", at=3)
    await c.hear("p", "तीन दिन से दरद बा। सीढ़ी चढ़ीले त छाती जकड़ जाला।", at=8)
    await c.hear("d", "Okay, take care.", at=12)
    await step("llm think", c.think(now=13))
    print("     intake:", {k: v.value for k, v in c.intake.items.items() if v.filled})
    print("     pending interventions:", [(p.kind, p.message_en) for p in c.policy.pending])
    print("     llm calls used:", c.brain.calls)


asyncio.run(main())
