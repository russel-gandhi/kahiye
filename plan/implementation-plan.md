# Kahiye: implementation plan (multilingual v1)

## ROUND 2 UPDATE (27 Nov 2026): approved, building now
Deadline **30 Nov, 11:59 pm**. Full idea, no scope cut: real multi-device live calls via LiveKit. Rules from `round2/brief.md` that change the plan:

1. **`docker compose up` must start and show the main screen with no keys and no `.env`.**
   - Compose runs `livekit/livekit-server --dev` (built-in `devkey`/`secret`, not a real secret) + backend + agent + frontend.
   - Every provider reports "key not set" instead of crashing; the agent still joins and shows captions as "key not set".
   - **"Load sample consultation"** replays a pre-recorded, pre-translated Bhojpuri consultation (checklist, missed-medicines alert, summary) with zero keys. This is what a judge sees locally.
2. **~300+ lines of our own code**, written during the hackathon. Fresh repo, our code only.
3. **Deck PDF must cover dependencies and their cost/availability risk** (Sarvam, Bhashini, LiveKit, Gemini, Groq fallback) + fallbacks.

### LLM decision (changed 27 Nov: no prepaid Anthropic billing)
**Google Gemini via a free Google AI Studio key**, official `google-genai` SDK, JSON-schema structured output (`response_json_schema`). Key: `GEMINI_API_KEY`, backend only.
- **Treat it as free tier.** A Google AI Plus subscription does not raise API limits (plan benefits apply in the AI Studio web UI only). Third-party readings of AI Studio (Nov 2026): Flash ≈ 20 requests/day, **Flash-Lite ≈ 500/day** → default `GEMINI_MODEL=gemini-3.5-flash-lite`. Check your project's limits in AI Studio.
- **Low-call design:** the brain runs once per batch (every 3 new turns or after a 4 s pause), immediately only for "Kahiye, …" or a doctor closing phrase, with a hard cap of `LLM_MAX_CALLS_PER_CALL=40` per consultation. The closing check also runs locally, so the missed-question reminder works even when the quota is gone.
- **Fallback:** `LLM_PROVIDER=groq` (free key, `openai/gpt-oss-120b`, JSON-schema strict mode) switches providers with no code change. Goes in the deck's dependency-risk section.
- The keyless sample consultation never calls any LLM (pure JSON replay).

### Deployment (live link, optional bonus but we want it)
| Piece | Where | Why |
|---|---|---|
| Real-time rooms | **LiveKit Cloud, free Build plan** | Managed WebRTC; 100 participants, 5 concurrent agent sessions, 1,000 agent-session minutes for agents hosted there ([limits](https://docs.livekit.io/deploy/admin/quotas-and-limits/)) |
| Agent worker | **LiveKit Cloud agent hosting** | Render's free tier excludes background workers; LiveKit hosts the agent on the same free plan |
| Backend (FastAPI: `/token`, `/languages`, `/sample`) | Render free web service (sleeps when idle) | Free; a cold start of a few seconds is acceptable |
| Frontend (Vite build) | Vercel or Render static site | Free, HTTPS (required for the microphone) |
| Secrets | Each host's env-var settings | Never in git |

Local (`docker compose`) and deployed use the same code; only env vars differ (`LIVEKIT_URL`, keys).

**Unverified, check first when deploying:** LiveKit Cloud agent hosting supports our Python agent on the free plan; Render free web service limits.

## 0. What exists today
Nothing to preserve: the project folder has only `research/` and `round1/` (markdown). No code, no git repo; no Kahiye repo on GitHub. This is a greenfield build. Nothing gets rewritten.

## 1. Verified provider facts this plan relies on (checked 27 Nov 2026)
| Need | Provider | Coverage for our 6 languages | Notes |
|---|---|---|---|
| Live STT | Sarvam **saaras:v4** realtime WebSocket | kn, gu, mr, hi, en ✔ · **Bhojpuri ✗** | `language_code="auto"` returns detected language on every partial/final. Keyterms (≤50) for drug names. 8/16 kHz only. **Odia code is `or-IN` here, `od-IN` elsewhere.** [docs](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/realtime-streaming) |
| Translation (colloquial) | Sarvam **mayura:v1** | kn, gu, mr, hi, en ✔ | English ↔ Indian only; modes incl. `modern-colloquial`, `code-mixed`; 1,000 chars. [docs](https://docs.sarvam.ai/api/api-guides-tutorials/models/mayura) |
| Translation (Indic ↔ Indic) | Sarvam **sarvam-translate:v1** | all 22 scheduled + en ✔ · Bhojpuri ✗ | Direct pairs like hi→gu; **formal style only**; 2,000 chars. [docs](https://docs.sarvam.ai/api/api-guides-tutorials/models/sarvam-translate) |
| TTS | Sarvam **bulbul:v4-flash** | kn, gu, mr, hi, en ✔ · Bhojpuri ✗ | 11 languages. [docs](https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul) |
| Bhojpuri (experimental) | **Bhashini** | ASR `iisc/asr-bho-t4`, NMT `iiith/nmt-all`, TTS `Bhashini/IISC/TTS` | Keys need manual DIBD approval; streaming support for Bhojpuri unconfirmed. [models](https://dibd-bhashini.gitbook.io/bhashini-apis/available-models-for-usage) |

**Translation routing rule:** if one side is English and both are in Mayura's list → Mayura (`modern-colloquial`; sounds like a person, not a form). Indic ↔ Indic → sarvam-translate (direct, no English pivot that loses meaning). Anything involving Bhojpuri → Bhashini adapter. All of this lives in one router, not scattered.

## 2. Architecture

```
 Browser (React+TS+Vite)              Backend (Python, uv)
 ┌──────────────────────┐   WebRTC   ┌──────────────────────────────────────────────┐
 │ Join screen:         │◄──────────►│ LiveKit room                                  │
 │  name, role, language│            │   └ Kahiye agent (livekit-agents worker)      │
 │  (or "auto-detect")  │            │       per participant track:                  │
 │ Call view:           │  data msgs │        STT stream (Sarvam / Bhashini)         │
 │  live captions in MY │◄───────────│       ConversationStore (unified turns)       │
 │  language + original │            │       TranslationRouter → per-listener text   │
 │ Intake checklist     │            │       IntakeState (checklist + evidence)      │
 │ Kahiye "speaking"    │            │       InterventionPolicy (when to speak)      │
 └──────────────────────┘            │       TTS (Bulbul / Bhashini) → agent track   │
         ▲ token only                │ FastAPI: POST /token (mints LiveKit JWT)      │
         └───────────────────────────│ All keys in backend .env, never in frontend   │
                                     └──────────────────────────────────────────────┘
```

### Why these choices
- **One STT stream per participant track** → speaker identity is free and exact (no diarization guessing). Each participant joins with `role` + `language` in LiveKit participant metadata.
- **Captions carry the translation, voice carries the agent.** If every utterance were re-spoken in 3 languages the call would be chaos. Everyone reads captions in their own language. Kahiye only *speaks* when it has something to say (re-ask, missed question, answering "Kahiye, …"), in the addressee's language. This is what makes it a participant rather than a translate button.
- **Pivot context in English, originals always kept.** The LLM reasons over one English timeline; each turn stores original text + detected language + every translation produced.

## 3. Modules (backend `backend/kahiye/`)
| File | Responsibility |
|---|---|
| `languages.py` + `languages.yaml` | **Language registry.** One entry per language: display name, native name, per-provider codes (`sarvam_stt`, `sarvam_translate`, `mayura`, `bulbul_speaker`, `bhashini_*`), capability flags, `status: stable|experimental`. Adding a language = one YAML entry. |
| `providers/base.py` | Protocols: `STTStream`, `Translator`, `TTS`. |
| `providers/sarvam_stt.py` | saaras:v4 realtime WebSocket wrapper (auto-detect, keyterms, partial/final events). |
| `providers/sarvam_translate.py` | Mayura + sarvam-translate behind one `Translator`. |
| `providers/sarvam_tts.py` | Bulbul v4-flash. |
| `providers/bhashini.py` | Experimental Bhojpuri ASR/NMT/TTS (REST chunks). Disabled unless keys present. |
| `routing.py` | `TranslationRouter.pick(src, dst)` and `capabilities(lang)`; falls back gracefully (e.g. Bhojpuri TTS → Hindi voice with a warning). |
| `conversation.py` | `Turn{id "L12", t, speaker_id, role, lang, original, translations{}}`, `ConversationStore`; renders the `[L12 03:41 Doctor/hi] …` view (pattern from cicada). |
| `intake.py` | Checklist schema (complaint, duration, meds, allergies, red flags, `not_yet_asked`), each item with evidence line IDs; freeze filled fields; bad LLM reply never overwrites good state. |
| `policy.py` | `InterventionPolicy`: speak if addressed by name, or a queued high-value item + ≥1.5 s silence across *all* tracks; cancel TTS on barge-in; rate-limit. Pure logic, fully unit-tested. |
| `brain.py` | LLM calls: update intake, decide what to say, draft the utterance. |
| `agent.py` | livekit-agents entrypoint wiring all of the above. |
| `api.py` | FastAPI `/token`, `/languages` (registry → UI), `/health`. |
| `settings.py` | pydantic-settings reading `.env` (`SARVAM_API_KEY`, `LIVEKIT_*`, LLM key, optional `BHASHINI_*`). |

Frontend `frontend/`: React + TS + Vite + `@livekit/components-react`. Screens: Join (name, role, language dropdown fed by `/languages`, "Auto-detect" default, experimental badge on Bhojpuri), Call (tiles, captions in my language with "show original" toggle, intake panel, Kahiye speaking indicator).

## 4. Phases (each ends runnable + tested)
1. **Skeleton & safety**: repo + git, `uv` backend, Vite frontend, `.env.example`, `.gitignore` for `.env`, `/token`, `/languages`. *Check:* pytest + frontend loads and joins an empty room.
2. **Registry + router + providers**: unit tests with fakes; one live smoke script per Sarvam API (STT on a WAV, translate pairs kn↔gu, hi→en, TTS per language). *Check:* every language in the table gets a real round-trip.
3. **Multi-party live captions**: agent transcribes every participant track, stores turns, broadcasts per-listener translations. *Check:* 3 browser tabs, 3 languages, captions correct + originals preserved.
4. **Kahiye as participant**: intake state, intervention policy, TTS in addressee's language, barge-in cancel. *Check:* policy unit tests + scripted demo (missed-medicines prompt fires once, at a pause).
5. **Bhojpuri experiment** (gated on Bhashini keys): measure latency + accuracy on 10 recorded clips; enable only if usable. Fallback: Maithili via Sarvam.
6. *(Later, separate)* keypad-phone dial-in (Exotel → LiveKit SIP) and same-phone diarization (cicada clusterer).

## 5. Decisions I need from you
1. **LLM for the brain** (intake + deciding when to speak): not specified. I'll check current options against docs before choosing.
2. **Voice policy**: agree that translations are captions and Kahiye only speaks for interventions? (Alternative: re-speak every utterance to listeners in other languages, which is closer to an interpreter but noisy with 3+ people.)
3. **LiveKit**: LiveKit Cloud free tier (fastest; India region) vs self-hosted via Docker Compose.
4. **Bhashini keys**: registered yet? Phase 5 waits on them.

## 6. Risks
- Sarvam rate limits / quota on a free key with 3–4 parallel STT streams. Measure in phase 2.
- `auto` language detection on very short utterances ("haan", "ji") will flap. Mitigation: per-participant language prior from the join screen; only switch after a confident final.
- Mayura's formal/colloquial mismatch vs sarvam-translate: Indic↔Indic will sound formal. Acceptable for v1; noted.
- Medical safety: the brain prompt forbids diagnosis/prescription; tests assert the agent never emits dosage/diagnosis phrasing.
