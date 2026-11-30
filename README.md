# Kahiye · कहिए

**Har awaaz, doctor tak** (every voice reaches the doctor).

Kahiye is a voice AI that joins India's teleconsultations as one more participant, so every patient is heard in their own language, including languages like Bhojpuri that today's voice AI leaves out.

Built for **India Runs on Voice**, a hackathon by Scaler × Wispr Flow (Healthcare access track).

| | |
|---|---|
| **Live demo** | https://kahiye-nvhq.onrender.com (free hosting: the first visit may take ~30–60 s to wake up) |
| **Demo video** | https://youtu.be/VBKZqBHN9I4 (2:48) |
| **Pitch deck** | [round2/Kahiye-pitch-deck.pdf](round2/Kahiye-pitch-deck.pdf) |

Try **Load sample consultation** on the live demo: a scripted Bhojpuri · Hindi · English call that needs no microphone.

## What it does
- Knows who said what, in which language, across patient, health worker, doctor and family.
- Shows everyone the conversation in their own language, with the original always kept.
- Keeps a live intake checklist (complaint, duration, medicines, allergies, warning signs).
- Speaks only when it matters: re-asks a misunderstood question, or reminds the doctor of what was never asked.
- Never diagnoses or prescribes. The doctor decides.

## Languages
Hindi, English, Kannada, Gujarati, Marathi (Sarvam AI) and Bhojpuri (experimental, via Bhashini).

## Run it
```bash
docker compose up --build
```
Open **http://localhost:3000**. No keys or `.env` needed:
- **Load sample consultation** replays a scripted Bhojpuri · Hindi · English consultation (captions in each viewer's language, the intake checklist, the missed-medicines reminder, the closing summary). All text is pre-written; no API calls.
- **Join a call** works too: open the link on 2–3 devices or tabs, pick a role and language each. Without keys, captions and the AI show "key not set".

To turn on live speech, translation and the AI participant, copy `.env.example` to `.env` and fill in the keys you have (Sarvam for speech, a free Gemini or Groq key for the brain, Bhashini for Bhojpuri), then `docker compose up` again.

| Port | Service |
|---|---|
| 3000 | Website (the app) |
| 8000 | API (`/api/health`, `/api/languages`, `/api/sample`, `/api/token`) |
| 7880 | LiveKit dev server (rooms) |

Live deployment: see [DEPLOY.md](DEPLOY.md).

### Without Docker (development)
```bash
cd backend && uv sync && uv run uvicorn kahiye.api:app --port 8000   # API
cd backend && uv run python -m kahiye.agent dev                      # AI participant (needs a LiveKit server)
cd frontend && npm install && npm run dev                            # website on :3000
cd backend && uv run pytest                                          # tests
```

## How it works
- Every participant joins a **LiveKit** room with a role and a language. The **Kahiye agent** joins the same room and runs one speech-to-text stream per participant, so it always knows who spoke.
- Each turn is translated for every listener (Sarvam Mayura for English ↔ Indian, sarvam-translate for Indian ↔ Indian, Bhashini for Bhojpuri), keeping the original.
- A small LLM brain (Gemini free tier, Groq fallback) updates the intake checklist in batches and decides whether Kahiye should speak: a re-ask, a reminder of an unasked question, or an answer when someone says "Kahiye, …". It never diagnoses or prescribes.
- Kahiye speaks only at a pause, in the listener's language (Sarvam Bulbul), and stops if someone talks over it.

| Piece | Code |
|---|---|
| Agent (LiveKit worker) | `backend/src/kahiye/agent.py` |
| Consultation state machine | `backend/src/kahiye/consultation.py` |
| Brain + LLM providers | `backend/src/kahiye/brain.py`, `llm.py` |
| When to speak | `backend/src/kahiye/policy.py` |
| Languages + translation routing | `backend/src/kahiye/languages.yaml`, `routing.py`, `translator.py` |
| API | `backend/src/kahiye/api.py` |
| Website | `frontend/src/` (Join, Call, Sample) |

## Repo layout
| Folder | Contents |
|---|---|
| `backend/` | Python agent, API and tests |
| `frontend/` | React + TypeScript website |
| `research/` | Problem research, judge/sponsor research, competitor and feasibility notes |
| `round1/` | Round 1 submissions: idea, prompt, impact |
| `round2/` | Round 2 brief and rules |
| `plan/` | Implementation plan |
| `bhashini/` | Bhashini API access request and presentation |

## Team
- Russel Gandhi
- Aadam Aftab Tamboli
