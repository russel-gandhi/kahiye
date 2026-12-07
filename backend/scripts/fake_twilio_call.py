"""Play the doctor in a judge-demo call against a local dev server (scripts/dev_phone_demo.py),
speaking the ConversationRelay WebSocket protocol the way Twilio would. Prints what the caller hears
and the dashboard link.

    cd backend; uv run python scripts/fake_twilio_call.py
"""

from __future__ import annotations

import asyncio
import json
import time
from urllib.parse import urlencode
from xml.etree import ElementTree

import httpx
import websockets

BASE = "http://127.0.0.1:8000"
LINES = [
    "Hello Sunita, what brings you here today?",
    "How long has it been, and does it get worse when you climb stairs?",
    "Any breathlessness or sweating with the pain?",
    "Okay. Please get an ECG done at the centre today. Take care.",
    "Thank you Kahiye. Sunita, are you taking any medicines? Any allergies?",
    "Good. Continue the BP tablet and come back tomorrow with the report.",
]


async def main() -> None:
    r = httpx.post(
        f"{BASE}/twilio/inbound",
        content=urlencode({"From": "+15550001234", "CallSid": "CAdev"}),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    relay = ElementTree.fromstring(r.text).find("./Connect/ConversationRelay")
    ws_url = relay.get("url")
    cid = ws_url.split("/")[-2]
    print("Dashboard:", f"http://localhost:3000/?call={cid}")
    print("Kahiye says:", relay.get("welcomeGreeting"))
    t0 = time.time()
    async with websockets.connect(ws_url) as ws:
        await ws.send(json.dumps({"type": "setup", "callSid": "CAdev", "from": "+15550001234"}))

        async def listen():
            async for raw in ws:
                msg = json.loads(raw)
                if msg.get("type") == "text":
                    print(f"  [{time.time() - t0:5.1f}s] hears: {msg['token']}")

        listener = asyncio.create_task(listen())
        await asyncio.sleep(float(__import__("os").environ.get("START_DELAY", "4")))
        for line in LINES:
            words = line.split()
            for i in range(1, len(words)):  # partial prompts while "speaking"
                await ws.send(json.dumps({"type": "prompt", "voicePrompt": " ".join(words[:i]), "last": False}))
                await asyncio.sleep(0.12)
            print(f"\n[{time.time() - t0:5.1f}s] Doctor: {line}")
            await ws.send(json.dumps({"type": "prompt", "voicePrompt": line, "lang": "en-IN", "last": True}))
            await asyncio.sleep(9)
        await asyncio.sleep(4)
        listener.cancel()
    print("\nHung up. The dashboard shows the summary.")


asyncio.run(main())
