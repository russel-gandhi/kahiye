"""One phone consultation: several Twilio call legs joined into one Consultation.

Each person is on their own call with their own ConversationRelay session, which turns their speech
into text and speaks text back in their language. This class does what the LiveKit agent does for
the web app, for phone legs:

- a finished utterance from one leg becomes a Turn (speaker known, because each leg is one person),
- the turn is translated and spoken on every other leg in that person's language ("Sunita: ..."),
- the same brain fills the checklist, and Kahiye speaks up through the same Policy,
- every event goes to dashboards watching the call (same event format as the web app).

No Twilio or network code here: a leg is just an async "send" function, so this is tested with fakes.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from ..consultation import Consultation
from ..conversation import Turn
from ..providers import KeyNotSet, ProviderError
from . import relay
from .npc import NAME as NPC_NAME
from .npc import SimulatedPatient

log = logging.getLogger("kahiye.phone")

Send = Callable[[dict], Awaitable[None]]
TICK_SECONDS = 0.25
NPC_PID = "npc-patient"


@dataclass
class Leg:
    pid: str
    send: Send
    lang: str  # our language code for this person on the phone
    heard_from: str | None = None  # whose line this leg heard last: name it again only on a change


class PhoneConsult:
    def __init__(
        self,
        cid: str,
        consult: Consultation,
        *,
        npc: SimulatedPatient | None = None,
        max_seconds: float | None = None,
        clock: Callable[[], float] = time.time,
    ):
        self.cid = cid
        self.consult = consult
        self.npc = npc
        self.max_seconds = max_seconds
        self.clock = clock
        self.started = clock()
        self.legs: dict[str, Leg] = {}
        self.speaking: set[str] = set()
        self.last_speech_end: float | None = None
        self.sinks: set[Send] = set()
        self.metrics: list[dict] = []
        self.thinking = asyncio.Lock()
        self.npc_lock = asyncio.Lock()
        self.summary: dict | None = None
        self.ended = False
        self._tasks: set[asyncio.Task] = set()
        if npc is not None:
            consult.join(NPC_PID, NPC_NAME, "patient", "hi")

    # --- participants and legs ------------------------------------------------------------

    def add(self, pid: str, name: str, role: str, lang: str) -> None:
        """Register a phone participant. Their language is what works on the phone (Bhojpuri -> Hindi)."""
        phone = self.consult.registry.phone_language(lang) or self.consult.registry.get("en")
        self.consult.join(pid, name, role, phone.code)

    async def attach(self, pid: str, send: Send) -> None:
        """Their call connected and its ConversationRelay WebSocket is open."""
        p = self.consult.participants[pid]
        self.legs[pid] = Leg(pid, send, p.lang)
        await self.broadcast(self.consult.participants_event())

    async def detach(self, pid: str) -> None:
        self.legs.pop(pid, None)
        self.speaking.discard(pid)
        await self.broadcast({"type": "notice", "text": f"{self._name(pid)} left the call."})
        if not self.legs and not self.ended:
            await self.end()

    def _name(self, pid: str) -> str:
        p = self.consult.participants.get(pid)
        return p.name if p else "Someone"

    # --- dashboards ---------------------------------------------------------------------

    async def broadcast(self, event: dict) -> None:
        for sink in list(self.sinks):
            try:
                await sink(event)
            except Exception:  # a closed dashboard must never break the call
                self.sinks.discard(sink)

    def state_events(self) -> list[dict]:
        """Everything a dashboard that joins late needs."""
        events = [
            self.consult.participants_event(),
            self.consult.intake_event(),
            {"type": "history", "turns": self.consult.conversation.to_public()},
            {"type": "metrics", "metrics": self.metrics},
        ]
        if self.summary:
            events.append(self.summary)
        return events

    # --- messages from a leg's ConversationRelay session ----------------------------------

    async def on_message(self, pid: str, msg: dict) -> None:
        kind = msg.get("type")
        if kind == "prompt":
            if not msg.get("last"):
                self.speaking.add(pid)  # partial prompt: they're mid-sentence, so Kahiye waits
                return
            self.speaking.discard(pid)
            now = self.clock()
            self.last_speech_end = now
            await self.heard(pid, str(msg.get("voicePrompt", "")), now)
        elif kind == "interrupt":
            # ConversationRelay already cut the voice on that leg; record that the caller barged in.
            await self.broadcast({"type": "barge_in", "speaker_id": pid, "heard": msg.get("utteranceUntilInterrupt")})
        elif kind == "error":
            log.warning("relay error on %s: %s", pid, msg.get("description"))

    async def heard(self, pid: str, text: str, t0: float | None = None) -> Turn | None:
        event, turn = await self.consult.hear(pid, text, at=t0)
        if event is None:
            return None
        await self.broadcast(event)
        await self.relay(turn, t0)
        if self.consult.is_urgent(turn):
            await self.think()
        if self.npc is not None and turn.role == "doctor":
            self._spawn(self._npc_reply())
        return turn

    async def relay(self, turn: Turn, t0: float | None = None) -> None:
        """Speak this turn on every other leg, in each listener's language."""
        for leg in list(self.legs.values()):
            if leg.pid == turn.speaker_id:
                continue
            line = turn.text_for(leg.lang)
            if line is None:
                try:
                    line = await self.consult.translator.translate(turn.original, turn.lang, leg.lang)
                    turn.translations[leg.lang] = line
                except (KeyNotSet, ProviderError) as e:
                    log.info("no %s translation for %s: %s", leg.lang, turn.id, e)
                    continue
            prefix = f"{turn.speaker_name}: " if leg.heard_from != turn.speaker_id else ""
            leg.heard_from = turn.speaker_id
            try:
                await leg.send(relay.text(prefix + line))
            except Exception:
                log.info("leg %s closed while relaying", leg.pid)
        if t0 is not None:
            metric = {"turn": turn.id, "ms": round((self.clock() - t0) * 1000)}
            self.metrics.append(metric)
            await self.broadcast({"type": "metric", **metric})

    # --- the brain and Kahiye's own voice --------------------------------------------------

    async def think(self) -> None:
        if self.thinking.locked():
            return
        async with self.thinking:
            for event in await self.consult.think(now=self.clock()):
                await self.broadcast(event)

    async def tick(self) -> None:
        """One step of the speaker loop: think when due, and let Kahiye speak when allowed."""
        if self.ended:
            return
        now = self.clock()
        if self.max_seconds is not None and now - self.started >= self.max_seconds:
            await self.end(goodbye=True)
            return
        if self.consult.think_due(now, self.last_speech_end) and not self.speaking:
            self._spawn(self.think())
        item = self.consult.next_intervention(now, bool(self.speaking), self.last_speech_end)
        if item is None:
            return
        _, _, event = await self.consult.say(item, at=now)
        await self.broadcast(event)
        turn = self.consult.conversation.get(event["turn"]["id"])  # by id: others may have spoken meanwhile
        if turn is not None:
            await self.relay(turn)

    async def run(self) -> None:
        while not self.ended:
            try:
                await self.tick()
            except Exception:
                log.exception("phone tick failed")
            await asyncio.sleep(TICK_SECONDS)

    def _last_doctor_turn(self) -> str | None:
        return next((t.id for t in reversed(self.consult.conversation.turns) if t.role == "doctor"), None)

    async def _npc_reply(self) -> None:
        """The simulated patient answers the doctor's latest line: one reply at a time, and never to
        a line the doctor has already moved past (that answer would arrive out of order)."""
        trigger = self._last_doctor_turn()
        await asyncio.sleep(0.4)  # a beat after the doctor's line has been passed on
        async with self.npc_lock:
            if trigger != self._last_doctor_turn():
                return  # the doctor spoke again; the newer reply task answers that instead
            text = await self.npc.respond(self.consult.conversation)
            if text and not self.ended and trigger == self._last_doctor_turn():
                self.last_speech_end = self.clock()
                await self.heard(NPC_PID, text, self.clock())

    def _spawn(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    # --- ending ---------------------------------------------------------------------------

    async def end(self, *, goodbye: bool = False) -> dict:
        if self.ended:
            return self.summary or {}
        self.ended = True
        await self.broadcast({"type": "summary_pending"})
        async with self.thinking:
            try:
                self.summary = await asyncio.wait_for(self.consult.summary(), timeout=45)
            except Exception as e:
                log.warning("summary failed: %s", type(e).__name__)
                self.summary = {
                    "type": "summary",
                    "doctor_summary": [],
                    "family_note": None,
                    "error": "Summary unavailable. The transcript and checklist are still here.",
                }
        await self.broadcast(self.summary)
        for leg in list(self.legs.values()):
            with contextlib.suppress(Exception):
                if goodbye:
                    await leg.send(relay.text("Thank you. This demo call is ending now. Goodbye.", interruptible=False))
                await leg.send(relay.end("consultation ended"))
        for task in list(self._tasks):
            task.cancel()
        return self.summary
