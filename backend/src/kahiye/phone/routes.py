"""HTTP and WebSocket routes for phone consultations.

Twilio-facing (every request signature-checked):
  POST /twilio/inbound             someone rang our number: the judge demo (caller = doctor)
  POST /twilio/leg/{cid}/{pid}     TwiML for a call Kahiye placed: open ConversationRelay
  POST /twilio/status/{cid}/{pid}  call ended / not answered
  WS   /twilio/relay/{cid}/{pid}   that leg's ConversationRelay session

App-facing:
  GET  /api/phone/status                is the phone path configured, and which number to dial
  POST /api/phone/consults              start a real call: Kahiye phones everyone (admin token)
  POST /api/phone/demo-call             "call me": the judge demo, rate-limited
  GET  /api/phone/consults/{cid}        state of a call
  WS   /api/phone/consults/{cid}/events live events for the dashboard (same format as the web app)
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import time
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..brain import Brain
from ..consultation import Consultation
from ..languages import registry
from ..llm_translator import LLMTranslator
from ..settings import Settings, settings
from . import relay
from .dialer import E164, DailyLimit, Dialer, TwilioDialer, signature_ok
from .npc import SimulatedPatient
from .session import PhoneConsult

log = logging.getLogger("kahiye.phone.routes")
router = APIRouter()

CONSULTS: dict[str, PhoneConsult] = {}
_created: dict[str, float] = {}
KEEP_SECONDS = 3 * 3600
ROLES = ("doctor", "health_worker", "patient", "family")
_demo_limit: DailyLimit | None = None


def get_dialer() -> Dialer:
    return TwilioDialer(settings())


def demo_limit() -> DailyLimit:
    global _demo_limit
    if _demo_limit is None:
        s = settings()
        _demo_limit = DailyLimit(s.phone_demo_calls_per_number_per_day, s.phone_demo_calls_per_day)
    return _demo_limit


# --- helpers ----------------------------------------------------------------------------


def _xml(body: str) -> Response:
    return Response(body, media_type="application/xml")


def _base(s: Settings) -> str:
    return s.public_base_url.rstrip("/")


def _ws_url(s: Settings, cid: str, pid: str) -> str:
    return _base(s).replace("https://", "wss://", 1).replace("http://", "ws://", 1) + f"/twilio/relay/{cid}/{pid}"


def _require_twilio(s: Settings) -> None:
    if not s.twilio_ready:
        raise HTTPException(503, "Twilio not configured (TWILIO_* and PUBLIC_BASE_URL)")


async def _verified_form(request: Request) -> dict:
    """Form fields of a Twilio webhook, after checking X-Twilio-Signature against our public URL
    (behind a proxy request.url is http://internal, so the URL Twilio signed is rebuilt)."""
    s = settings()
    form = dict(await request.form())
    url = _base(s) + request.url.path + (f"?{request.url.query}" if request.url.query else "")
    if not signature_ok(s, url, form, request.headers.get("X-Twilio-Signature", "")):
        raise HTTPException(403, "bad Twilio signature")
    return form


TwilioForm = Annotated[dict, Depends(_verified_form)]
DialerDep = Annotated[Dialer, Depends(get_dialer)]


def _new_consult(demo: bool) -> PhoneConsult:
    for cid in [c for c, t in _created.items() if time.time() - t > KEEP_SECONDS]:
        CONSULTS.pop(cid, None)
        _created.pop(cid, None)
    s = settings()
    llm = s.make_llm()
    consult = Consultation(
        registry(), LLMTranslator(registry(), llm), Brain(llm), max_llm_calls=s.llm_max_calls_per_call
    )
    cid = secrets.token_urlsafe(9)
    pc = PhoneConsult(
        cid,
        consult,
        npc=SimulatedPatient(llm) if demo else None,
        max_seconds=s.phone_demo_max_seconds if demo else None,
    )
    CONSULTS[cid] = pc
    _created[cid] = time.time()
    asyncio.get_running_loop().create_task(pc.run())
    return pc


def _get(cid: str) -> PhoneConsult:
    pc = CONSULTS.get(cid)
    if pc is None:
        raise HTTPException(404, "no such call")
    return pc


def _greeting(lang: str) -> str:
    return relay.GREETINGS.get(lang, relay.GREETINGS["en"])


# --- Twilio-facing ----------------------------------------------------------------------


@router.post("/twilio/inbound")
async def inbound(form: TwilioForm) -> Response:
    """Anyone who rings the number gets the judge demo: they are the doctor, the patient is simulated."""
    s = settings()
    caller = str(form.get("From", "unknown"))
    if not demo_limit().allow(caller):
        return _xml(relay.say_twiml("Sorry, the Kahiye demo line has reached its daily limit. Please try tomorrow."))
    pc = _new_consult(demo=True)
    pc.add("doctor", "Doctor", "doctor", "en")
    return _xml(relay.connect_twiml(_ws_url(s, pc.cid, "doctor"), "en-IN", relay.DEMO_GREETING))


@router.post("/twilio/leg/{cid}/{pid}")
async def leg(cid: str, pid: str, form: TwilioForm) -> Response:
    s = settings()
    pc = CONSULTS.get(cid)
    if pc is None or pid not in pc.consult.participants or pc.ended:
        return _xml(relay.say_twiml("Sorry, this Kahiye consultation has already ended."))
    lang = registry().get(pc.consult.participants[pid].lang)
    greeting = relay.DEMO_GREETING if pc.npc is not None else _greeting(lang.code)
    return _xml(relay.connect_twiml(_ws_url(s, cid, pid), lang.code_for("twilio"), greeting))


@router.post("/twilio/status/{cid}/{pid}")
async def status_callback(cid: str, pid: str, form: TwilioForm) -> dict:
    pc = CONSULTS.get(cid)
    call_status = str(form.get("CallStatus", ""))
    if pc and call_status in ("busy", "failed", "no-answer", "canceled") and pid not in pc.legs:
        name = pc.consult.participants.get(pid).name if pid in pc.consult.participants else "Someone"
        await pc.broadcast({"type": "notice", "text": f"{name} didn't answer ({call_status})."})
    return {"ok": True}


@router.websocket("/twilio/relay/{cid}/{pid}")
async def relay_socket(ws: WebSocket, cid: str, pid: str) -> None:
    s = settings()
    pc = CONSULTS.get(cid)
    sig = ws.headers.get("X-Twilio-Signature", "")
    # Twilio signs the WebSocket handshake; the docs don't say whether as wss:// or https://.
    signed = [_ws_url(s, cid, pid), f"{_base(s)}/twilio/relay/{cid}/{pid}"]
    if not any(signature_ok(s, url, {}, sig) for url in signed):
        await ws.close(code=1008)
        return
    if pc is None or pid not in pc.consult.participants:
        await ws.close(code=1008)
        return
    await ws.accept()

    async def send(msg: dict) -> None:
        await ws.send_json(msg)

    await pc.attach(pid, send)
    try:
        while True:
            await pc.on_message(pid, await ws.receive_json())
    except WebSocketDisconnect:
        pass
    except Exception:
        log.exception("relay socket %s/%s failed", cid, pid)
    finally:
        await pc.detach(pid)


# --- app-facing -------------------------------------------------------------------------


@router.get("/api/phone/status")
def phone_status() -> dict:
    s = settings()
    return {
        "configured": s.twilio_ready,
        "number": s.twilio_phone_number if s.twilio_ready else "",
        "languages": [
            {**lang.to_public(), "phone_as": registry().phone_language(lang.code).code}
            for lang in registry().phone_languages()
        ],
    }


class PhonePerson(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    role: str
    lang: str
    phone: str = Field(min_length=8, max_length=16)


class StartCall(BaseModel):
    people: list[PhonePerson] = Field(min_length=2, max_length=6)


@router.post("/api/phone/consults")
async def start_call(req: StartCall, dialer: DialerDep, x_kahiye_admin: Annotated[str, Header()] = "") -> dict:
    """Kahiye phones every participant into one consultation."""
    s = settings()
    _require_twilio(s)
    if not s.phone_admin_token or not secrets.compare_digest(x_kahiye_admin, s.phone_admin_token):
        raise HTTPException(401, "admin token required to start a call")
    for p in req.people:
        if p.role not in ROLES:
            raise HTTPException(400, f"role must be one of {', '.join(ROLES)}")
        if registry().phone_language(p.lang) is None:
            raise HTTPException(400, f"{p.lang} is not available on the phone")
        if not E164.match(p.phone):
            raise HTTPException(400, "phone numbers must be in international format, e.g. +919812345678")
    pc = _new_consult(demo=False)
    for i, p in enumerate(req.people):
        pid = f"{p.role}-{i}"
        pc.add(pid, p.name, p.role, p.lang)
        await dialer.call(
            p.phone,
            f"{_base(s)}/twilio/leg/{pc.cid}/{pid}",
            f"{_base(s)}/twilio/status/{pc.cid}/{pid}",
            time_limit=3600,
        )
    return {"id": pc.cid}


class DemoCall(BaseModel):
    phone: str = Field(min_length=8, max_length=16)


@router.post("/api/phone/demo-call")
async def demo_call(req: DemoCall, dialer: DialerDep) -> dict:
    """Kahiye rings this number for the judge demo (you are the doctor; the patient is simulated)."""
    s = settings()
    _require_twilio(s)
    if not E164.match(req.phone):
        raise HTTPException(400, "use international format, e.g. +14155550123")
    if not demo_limit().allow(req.phone):
        raise HTTPException(429, "demo call limit reached for today")
    pc = _new_consult(demo=True)
    pc.add("doctor", "Doctor", "doctor", "en")
    await dialer.call(
        req.phone,
        f"{_base(s)}/twilio/leg/{pc.cid}/doctor",
        f"{_base(s)}/twilio/status/{pc.cid}/doctor",
        time_limit=s.phone_demo_max_seconds + 30,
    )
    return {"id": pc.cid}


@router.get("/api/phone/consults/{cid}")
def consult_state(cid: str) -> dict:
    pc = _get(cid)
    return {"id": cid, "ended": pc.ended, "demo": pc.npc is not None, "events": pc.state_events()}


@router.websocket("/api/phone/consults/{cid}/events")
async def consult_events(ws: WebSocket, cid: str) -> None:
    pc = CONSULTS.get(cid)
    if pc is None:
        await ws.close(code=1008)
        return
    await ws.accept()

    async def sink(event: dict) -> None:
        await ws.send_json(event)

    for event in pc.state_events():
        await sink(event)
    pc.sinks.add(sink)
    try:
        while True:
            await ws.receive_text()  # dashboards only listen; this just waits for them to leave
    except WebSocketDisconnect:
        pass
    finally:
        pc.sinks.discard(sink)
