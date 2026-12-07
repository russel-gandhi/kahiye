"""HTTP API for the browser: room tokens, the language list, key status, the sample consultation
and on-demand speech for the family note. Starts and answers with no keys configured.

Run locally: `uv run uvicorn kahiye.api:app --reload --port 8000`
"""

from __future__ import annotations

import json
import os
import re
import secrets
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from livekit import api as lk
from pydantic import BaseModel, Field

from .languages import UnsupportedLanguage, registry
from .phone.routes import router as phone_router
from .providers import KeyNotSet, ProviderError
from .providers.bhashini import Bhashini
from .providers.sarvam_text import SarvamText
from .settings import settings

SAMPLE_FILE = Path(__file__).with_name("sample.json")
ROLES = ("doctor", "health_worker", "patient", "family")

app = FastAPI(title="Kahiye API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings().cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(phone_router)  # before the website catch-all below


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/status")
def status() -> dict:
    """Which keys are configured, so the UI can say "key not set" instead of failing silently."""
    return {"keys": settings().status()}


@app.get("/api/languages")
def languages() -> dict:
    return {"languages": [lang.to_public() for lang in registry().all()]}


@lru_cache(maxsize=1)
def _sample() -> dict:
    return json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))


@app.get("/api/sample")
def sample() -> dict:
    return _sample()


class TokenRequest(BaseModel):
    room: str = Field(default="", max_length=40)
    name: str = Field(min_length=1, max_length=60)
    role: str
    lang: str = "auto"


def new_room_code() -> str:
    return "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))


@app.post("/api/token")
def token(req: TokenRequest) -> dict:
    if req.role not in ROLES:
        raise HTTPException(400, f"role must be one of {', '.join(ROLES)}")
    if req.lang != "auto" and req.lang not in registry():
        raise HTTPException(400, "unknown language")
    room = re.sub(r"[^A-Za-z0-9-]", "", req.room).upper() or new_room_code()
    s = settings()
    identity = f"{req.role}-{secrets.token_hex(3)}"
    jwt = (
        lk.AccessToken(s.livekit_api_key, s.livekit_api_secret)
        .with_identity(identity)
        .with_name(req.name)
        .with_metadata(json.dumps({"name": req.name, "role": req.role, "lang": req.lang}))
        .with_grants(lk.VideoGrants(room_join=True, room=room, can_publish=True, can_subscribe=True))
        .to_jwt()
    )
    return {"token": jwt, "room": room, "identity": identity, "url": s.livekit_public_url or s.livekit_url}


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    lang: str


@app.post("/api/speak")
async def speak(req: SpeakRequest) -> Response:
    """WAV audio of a text in a language (used for the family voice note's Play button)."""
    s = settings()
    try:
        # This text is already in req.lang. Do not silently pronounce Bhojpuri
        # text with a Hindi voice and label the result as Bhojpuri.
        lang = registry().get(req.lang)
    except UnsupportedLanguage as e:
        raise HTTPException(400, str(e)) from e
    try:
        if lang.tts == "bhashini":
            audio = await Bhashini(s.bhashini_user_id, s.bhashini_api_key, s.bhashini_pipeline_id).speak(
                req.text, lang.code_for("bhashini")
            )
        else:
            audio = await SarvamText(s.sarvam_api_key).speak(req.text, lang.code_for("sarvam"))
    except KeyNotSet as e:
        raise HTTPException(503, f"{e.service} key not set") from e
    except ProviderError as e:
        raise HTTPException(502, str(e)) from e
    return Response(audio, media_type="audio/wav")


# --- the website, for single-service deploys (Render) ---------------------------------------
# When STATIC_DIR points at the built frontend, this same server serves it, so the browser talks
# to one origin (no CORS, no API URL baked into the bundle). Local docker-compose uses nginx instead.
_static = os.environ.get("STATIC_DIR")
if _static and Path(_static).is_dir():
    _index = Path(_static) / "index.html"
    app.mount("/assets", StaticFiles(directory=Path(_static) / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        file = (Path(_static) / path).resolve()
        if path and file.is_file() and Path(_static).resolve() in file.parents:
            return FileResponse(file)
        return FileResponse(_index)  # client-side routes (e.g. ?room=ABC123) all load the app
