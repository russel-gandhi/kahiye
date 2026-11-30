"""The LiveKit worker: Kahiye joins every consultation room as a participant.

Per human participant: a VAD stream (who is speaking, when they stop) and a speech-to-text path
(Sarvam streaming, or Bhashini per utterance for Bhojpuri). Transcripts go to Consultation; its
events are broadcast to every browser on the "kahiye" data topic. Kahiye's voice is its own audio
track, cut the moment anyone talks over it.

Run locally: `uv run python -m kahiye.agent dev`
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import time
import wave

from livekit import rtc
from livekit.agents import AutoSubscribe, JobContext, JobProcess, WorkerOptions, cli, stt, vad
from livekit.plugins import sarvam, silero

from .brain import Brain
from .consultation import Consultation
from .languages import registry
from .providers import KeyNotSet, ProviderError
from .providers.bhashini import Bhashini
from .providers.sarvam_text import SarvamText
from .settings import settings
from .translator import Translator

log = logging.getLogger("kahiye.agent")

TOPIC = "kahiye"  # agent -> browsers
CONTROL_TOPIC = "kahiye-control"  # browsers -> agent
OUT_RATE = 24000  # Kahiye's voice track sample rate
STT_RATE = 16000


def prewarm(proc: JobProcess) -> None:
    proc.userdata["vad"] = silero.VAD.load()
    # Importing the LLM SDKs blocks for ~0.4 s; do it here, not mid-call where it stutters audio.
    import google.genai.types  # noqa: F401
    import groq  # noqa: F401


class Room:
    """Everything one running consultation needs, wired to one LiveKit room."""

    def __init__(self, ctx: JobContext):
        s = settings()
        self.ctx = ctx
        self.vad: vad.VAD = ctx.proc.userdata["vad"]
        self.bhashini = Bhashini(s.bhashini_user_id, s.bhashini_api_key, s.bhashini_pipeline_id)
        self.sarvam_key = s.sarvam_api_key
        self.consult = Consultation(
            registry(),
            Translator(registry(), SarvamText(s.sarvam_api_key), self.bhashini),
            Brain(s.make_llm()),
            bhashini_ready=s.bhashini_ready,
            max_llm_calls=s.llm_max_calls_per_call,
        )
        self.thinking = asyncio.Lock()  # one brain call at a time
        self.status = s.status()
        self.speaking: set[str] = set()
        self.last_speech_end: float | None = None
        self.source = rtc.AudioSource(OUT_RATE, 1)
        self.playback: asyncio.Task | None = None
        self.tasks: dict[str, list[asyncio.Task]] = {}
        self.summarizing = False

    # --- messaging ----------------------------------------------------------------------

    async def send(self, event: dict) -> None:
        payload = json.dumps(event, ensure_ascii=False)
        await self.ctx.room.local_participant.publish_data(payload, reliable=True, topic=TOPIC)

    async def send_state(self) -> None:
        """Everything a (late-joining) browser needs to render the call."""
        await self.send({"type": "status", "keys": self.status})
        await self.send(self.consult.participants_event())
        await self.send(self.consult.intake_event())
        await self.send({"type": "history", "turns": self.consult.conversation.to_public()})

    # --- participants -------------------------------------------------------------------

    def register(self, p: rtc.RemoteParticipant) -> dict:
        try:
            meta = json.loads(p.metadata or "{}")
        except ValueError:
            meta = {}
        name, role, lang = meta.get("name") or p.name, meta.get("role", ""), meta.get("lang", "auto")
        return self.consult.join(p.identity, name, role, lang)

    async def on_join(self, p: rtc.RemoteParticipant) -> None:
        if p.identity not in self.consult.participants:
            self.register(p)
        await self.send(self.consult.participants_event())

    async def on_leave(self, p: rtc.RemoteParticipant) -> None:
        for task in self.tasks.pop(p.identity, []):
            task.cancel()
        self.speaking.discard(p.identity)
        await self.send(self.consult.leave(p.identity))

    # --- listening ----------------------------------------------------------------------

    def listen(self, track: rtc.Track, p: rtc.RemoteParticipant) -> None:
        if p.identity not in self.consult.participants:
            # A track can arrive before the scheduled participant_connected coroutine.
            asyncio.create_task(self.send(self.register(p)))
        if p.identity in self.tasks:
            for task in self.tasks.pop(p.identity):
                task.cancel()
        audio = rtc.AudioStream(track, sample_rate=STT_RATE, num_channels=1)
        vad_stream = self.vad.stream()
        participant = self.consult.participants[p.identity]
        lang = registry().get(participant.lang)
        use_bhashini = not participant.auto and lang.stt == "bhashini"
        stt_stream = None if use_bhashini else self._sarvam_stream(participant)

        async def pump():
            async for ev in audio:
                vad_stream.push_frame(ev.frame)
                if stt_stream is not None:
                    stt_stream.push_frame(ev.frame)

        async def on_vad():
            async for ev in vad_stream:
                if ev.type == vad.VADEventType.START_OF_SPEECH:
                    self.speaking.add(p.identity)
                    self.barge_in()
                elif ev.type == vad.VADEventType.END_OF_SPEECH:
                    self.speaking.discard(p.identity)
                    self.last_speech_end = time.time()
                    if use_bhashini:
                        asyncio.create_task(self._bhashini_utterance(p.identity, ev.frames))

        async def on_stt():
            async for ev in stt_stream:
                if ev.type == stt.SpeechEventType.FINAL_TRANSCRIPT and ev.alternatives:
                    alt = ev.alternatives[0]
                    detected = registry().from_provider_code("sarvam", str(alt.language or ""))
                    await self.heard(p.identity, alt.text, detected.code if detected else None)

        tasks = [asyncio.create_task(pump()), asyncio.create_task(on_vad())]
        if stt_stream is not None:
            tasks.append(asyncio.create_task(on_stt()))
        self.tasks[p.identity] = tasks

    def _sarvam_stream(self, participant):
        if not self.sarvam_key:
            asyncio.create_task(self.send({"type": "notice", "text": "Sarvam key not set: live captions are off."}))
            return None
        language = "unknown" if participant.auto else registry().get(participant.lang).code_for("sarvam")
        engine = sarvam.STT(language=language, model="saaras:v4", api_key=self.sarvam_key)
        return engine.stream()

    async def _bhashini_utterance(self, pid: str, frames: list[rtc.AudioFrame]) -> None:
        if not frames:
            return
        wav = rtc.combine_audio_frames(frames).to_wav_bytes()
        try:
            text = await self.bhashini.transcribe(wav, "bho", STT_RATE)
        except KeyNotSet:
            await self.send({"type": "notice", "text": "Bhashini key not set: Bhojpuri captions are off."})
            return
        except ProviderError as e:
            log.warning("bhashini asr: %s", e)
            return
        await self.heard(pid, text, "bho")

    async def heard(self, pid: str, text: str, detected: str | None) -> None:
        event, turn = await self.consult.hear(pid, text, detected)
        if event is None:
            return
        await self.send(event)
        if self.consult.is_urgent(turn):  # "Kahiye, ..." or the doctor wrapping up: decide now
            await self.think()

    async def think(self, *, wait: bool = False) -> None:
        if self.thinking.locked() and not wait:
            return
        async with self.thinking:
            for e in await self.consult.think():
                await self.send(e)

    # --- speaking -----------------------------------------------------------------------

    def barge_in(self) -> None:
        if self.playback and not self.playback.done():
            self.playback.cancel()
            self.source.clear_queue()

    async def speaker_loop(self) -> None:
        while True:
            await asyncio.sleep(0.25)
            if self.consult.think_due(time.time(), self.last_speech_end) and not self.speaking:
                asyncio.create_task(self.think())  # batched: every few turns or on a pause
            if self.playback and not self.playback.done():
                continue
            item = self.consult.next_intervention(time.time(), bool(self.speaking), self.last_speech_end)
            if item is None:
                continue
            lang, text, event = await self.consult.say(item)
            await self.send(event)
            self.playback = asyncio.create_task(self.speak(text, lang))

    async def speak(self, text: str, lang_code: str) -> None:
        lang = registry().get(lang_code)
        try:
            if lang.tts == "bhashini":
                frames = wav_frames(await self.bhashini.speak(text, lang.code_for("bhashini")))
            elif self.sarvam_key:
                engine = sarvam.TTS(
                    target_language_code=lang.code_for("sarvam"), model="bulbul:v4-flash", api_key=self.sarvam_key
                )
                frames = [a.frame async for a in engine.synthesize(text)]
            else:
                return  # no voice without a key; the line is still shown as a caption
        except (KeyNotSet, ProviderError) as e:
            log.info("tts unavailable: %s", e)
            return
        resampler = None
        for frame in frames:
            if frame.sample_rate != OUT_RATE:
                resampler = resampler or rtc.AudioResampler(frame.sample_rate, OUT_RATE)
                for f in resampler.push(frame):
                    await self.source.capture_frame(f)
            else:
                await self.source.capture_frame(frame)

    # --- control from browsers ----------------------------------------------------------

    async def on_control(self, packet: rtc.DataPacket) -> None:
        try:
            msg = json.loads(packet.data)
        except ValueError:
            return
        if msg.get("type") == "hello":
            await self.send_state()
        elif msg.get("type") == "end_call" and not self.summarizing:
            self.summarizing = True
            try:
                await self.send({"type": "summary_pending"})
                await self.think(wait=True)  # finish an in-flight batch before summarizing
                async with self.thinking:
                    result = await asyncio.wait_for(self.consult.summary(), timeout=45)
                await self.send(result)
            except Exception as e:
                log.warning("summary failed: %s", type(e).__name__)
                await self.send(
                    {
                        "type": "summary",
                        "doctor_summary": [],
                        "family_note": None,
                        "error": "Summary unavailable. Your transcript and checklist are still here. Please retry.",
                    }
                )
            finally:
                self.summarizing = False


def wav_frames(data: bytes) -> list[rtc.AudioFrame]:
    with wave.open(io.BytesIO(data)) as w:
        rate, channels = w.getframerate(), w.getnchannels()
        pcm = w.readframes(w.getnframes())
    samples = len(pcm) // (2 * channels)
    return [rtc.AudioFrame(pcm, rate, channels, samples)]


async def entrypoint(ctx: JobContext) -> None:
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    room = Room(ctx)

    track = rtc.LocalAudioTrack.create_audio_track("kahiye-voice", room.source)
    await ctx.room.local_participant.publish_track(
        track, rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE)
    )

    @ctx.room.on("participant_connected")
    def _joined(p: rtc.RemoteParticipant):
        asyncio.create_task(room.on_join(p))

    @ctx.room.on("participant_disconnected")
    def _left(p: rtc.RemoteParticipant):
        asyncio.create_task(room.on_leave(p))

    @ctx.room.on("track_subscribed")
    def _track(track: rtc.Track, _pub: rtc.RemoteTrackPublication, p: rtc.RemoteParticipant):
        if track.kind == rtc.TrackKind.KIND_AUDIO:
            room.listen(track, p)

    @ctx.room.on("data_received")
    def _data(packet: rtc.DataPacket):
        if packet.topic == CONTROL_TOPIC:
            asyncio.create_task(room.on_control(packet))

    for p in ctx.room.remote_participants.values():
        await room.on_join(p)
        for pub in p.track_publications.values():
            if pub.track and pub.track.kind == rtc.TrackKind.KIND_AUDIO:
                room.listen(pub.track, p)

    await room.send_state()
    asyncio.create_task(room.speaker_loop())


def main() -> None:
    s = settings()
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            prewarm_fnc=prewarm,
            ws_url=s.livekit_url,
            api_key=s.livekit_api_key,
            api_secret=s.livekit_api_secret,
        )
    )


if __name__ == "__main__":
    main()
