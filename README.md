<div align="center">

# 🎙️ Kahiye · कहिए

### *Har awaaz, doctor tak* — every voice reaches the doctor

**A voice AI that joins India's teleconsultations as one more participant,**
**so every patient is heard in their own language.**

[![Live demo](https://img.shields.io/badge/▶_Live_demo-kahiye--nvhq.onrender.com-1F5E4B?style=for-the-badge)](https://kahiye-nvhq.onrender.com)
[![Demo video](https://img.shields.io/badge/▶_Demo_video-2:48-D9772E?style=for-the-badge&logo=youtube&logoColor=white)](https://youtu.be/VBKZqBHN9I4)
[![Pitch deck](https://img.shields.io/badge/📄_Pitch_deck-PDF-1B2430?style=for-the-badge)](hackathons/india-runs-on-voice-2026/round2/Kahiye-pitch-deck.pdf)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LiveKit](https://img.shields.io/badge/LiveKit-agents-1F5E4B)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black)
![Sarvam](https://img.shields.io/badge/Sarvam-STT_·_Translate_·_TTS-D9772E)
![Gemini](https://img.shields.io/badge/Gemini-brain-4285F4?logo=googlegemini&logoColor=white)
![Tests](https://img.shields.io/badge/tests-85_passing-2ea44f)
![Docker](https://img.shields.io/badge/docker_compose_up-no_keys_needed-2496ED?logo=docker&logoColor=white)

*Healthcare access · built in the open across hackathons ([entries](hackathons/README.md))*

</div>

---

> **👉 Try it in 10 seconds:** open the [live demo](https://kahiye-nvhq.onrender.com) and click **Load sample consultation** — a Bhojpuri · Hindi · English call that needs no microphone.
> *(Free hosting: the first visit may take ~30–60 s to wake up.)*

## 💔 The problem

<table>
<tr>
<td align="center"><h2>5 crore+</h2>people speak <b>Bhojpuri</b> as their mother tongue — counted as "Hindi" by the census, skipped by speech AI</td>
<td align="center"><h2>~3 lakh</h2>government teleconsultations <b>every day</b> on eSanjeevani</td>
<td align="center"><h2>93%</h2>are <b>group calls</b>: patient + health worker + a distant doctor</td>
<td align="center"><h2>~2 min</h2>average consultation — no time to lose in translation</td>
</tr>
</table>

A woman in rural Bihar describes chest pain in Bhojpuri. A health worker half-translates it into an English-first system. Questions about **medicines and allergies never get asked**. Her son, who knows her medicines, isn't on the call.

## ✨ What Kahiye does

| | |
|---|---|
| 🗣️ **Knows who said what** | Every person joins from their own device, so each sentence is tied to a speaker, role and language |
| 🌐 **Everyone in their own language** | Live captions translated for each listener — the original words always one tap away |
| 🔊 **Reads aloud to patients** | For patients who can't read, others' lines are spoken in their language on their own device (mic muted while it reads) |
| 📋 **Live intake checklist** | Complaint, duration, medicines, allergies, warning signs — **every value cites the line it came from** |
| 🙋 **Speaks up only when it matters** | Re-asks a misunderstood question · reminds the doctor of what was never asked · answers *"Kahiye, …"* |
| 📝 **After the call** | A cited case summary for the doctor + next steps for the family in their language |
| 🩺 **Never diagnoses** | Kahiye listens, asks, translates and summarises. **The doctor decides.** |

## 🎬 A consultation, step by step

```mermaid
sequenceDiagram
    autonumber
    participant P as 👩 Patient (Hindi/Bhojpuri)
    participant K as 🎙️ Kahiye
    participant D as 🩺 Doctor (English)
    P->>K: "तीन दिन से दरद बा" (speaks)
    K->>D: 📝 "Pain for three days" (caption)
    K-->>K: 📋 checklist: duration = 3 days [L3]
    D->>K: "Okay, please get an ECG. Take care."
    K->>P: 📝 + 🔊 same line in her language
    Note over K: Doctor is wrapping up,<br/>but medicines & allergies are unasked
    K->>D: 🔊 "Doctor, we haven't asked about her medicines and allergies yet."
    D->>P: asks · family answers
    K-->>K: 📋 checklist complete
    K->>D: 📝 cited case summary
    K->>P: 📝 next steps in her language
```

## 🏗️ How it works

```mermaid
flowchart LR
    U["👥 Patient · Health worker<br/>Doctor · Family<br/>any browser, no app"]
    R["📡 LiveKit room<br/>one audio track per person"]
    K["🎙️ Kahiye agent"]
    STT["🎧 Speech-to-text<br/>Sarvam saaras:v4<br/>Bhashini for Bhojpuri"]
    TL["🧵 Shared timeline<br/>speaker · role · language<br/>original + translations"]
    TR["🌐 Translate per listener<br/>Mayura · sarvam-translate"]
    B["🧠 Brain: Gemini, batched<br/>checklist · gaps · re-asks"]
    POL{"⏸️ Quiet for 1.5 s?<br/>Cooldown passed?"}
    V["🔊 Sarvam voice<br/>in the listener's language"]

    U <-->|voice| R
    R --> K --> STT --> TL
    TL --> TR -->|captions| U
    TL --> B --> POL
    POL -->|yes| V --> R

    classDef warm fill:#FBEBDD,stroke:#D9772E,color:#1B2430
    classDef green fill:#E4F0EB,stroke:#1F5E4B,color:#1B2430
    class K,POL,V warm
    class STT,TL,TR,B green
```

### Why it can be trusted

```mermaid
flowchart TD
    A["🧠 LLM proposes a checklist value"] --> E{"Cites a real<br/>transcript line?"}
    E -->|no| X["🗑️ Discarded"]
    E -->|yes| N{"Field already filled?"}
    N -->|no| OK["✅ Saved, with its citation"]
    N -->|yes| L{"Cites a LATER line?<br/>(a correction)"}
    L -->|no| X
    L -->|yes| OK
    style X fill:#fde2e2,stroke:#c0392b
    style OK fill:#E4F0EB,stroke:#1F5E4B
```

- **Kahiye never talks too much:** it speaks only after ≥1.5 s of silence, at most once every 30 s unprompted, never repeats a reminder, and **stops instantly if someone talks over it**.
- **Low-cost by design:** the LLM runs once per batch of turns (every 3 turns or a 4 s pause), with a per-call cap and the last call reserved for the summary. The missed-question reminder **still works with no LLM at all**.

## 🌏 Languages

| Language | Speech-to-text | Translation | Voice | Status |
|---|:---:|:---:|:---:|---|
| हिन्दी Hindi | ✅ | ✅ | ✅ | Live (Sarvam) |
| English | ✅ | ✅ | ✅ | Live (Sarvam) |
| ಕನ್ನಡ Kannada | ✅ | ✅ | ✅ | Live (Sarvam) |
| ગુજરાતી Gujarati | ✅ | ✅ | ✅ | Live (Sarvam) |
| मराठी Marathi | ✅ | ✅ | ✅ | Live (Sarvam) |
| भोजपुरी Bhojpuri | 🔧 | 🔧 | 🔧 | Built for Bhashini · waiting for API approval · shown in the sample |

Adding a language is **one entry** in [`languages.yaml`](backend/src/kahiye/languages.yaml) — no code changes.

## 🧩 Dependencies & fallbacks

```mermaid
flowchart LR
    S["Sarvam AI<br/>speech · translate · voice"] -. if costly or down .-> S2["Bhashini<br/>(government, free for PoC)"]
    G["Gemini<br/>free tier"] -. quota out .-> G2["Groq<br/>(one setting)"]
    L["LiveKit Cloud"] -. limits .-> L2["Self-host LiveKit<br/>(open source, runs in our Docker)"]
    R["Render"] -. sleeps .-> R2["Any Docker host"]
```

Every feature that needs a key shows **"key not set"** instead of crashing — the app always starts.

## 🚀 Run it yourself

> The [live demo](https://kahiye-nvhq.onrender.com) is the quickest way to try Kahiye. This section is for running the code locally: the whole stack starts with one command.

```bash
docker compose up --build
```

Open **http://localhost:3000** — **no keys or `.env` needed.** The sample consultation works offline; live calls show "key not set" until you add keys.

<details>
<summary><b>Turn on live speech, translation and the AI</b></summary>

Copy `.env.example` to `.env`, fill in what you have, then `docker compose up` again:

| Key | Used for |
|---|---|
| `SARVAM_API_KEY` | Speech-to-text, translation, Kahiye's voice |
| `GEMINI_API_KEY` *(or `GROQ_API_KEY` + `LLM_PROVIDER=groq`)* | The brain |
| `BHASHINI_*` | Bhojpuri |

| Port | Service |
|---|---|
| 3000 | Website |
| 8000 | API (`/api/health`, `/api/languages`, `/api/sample`, `/api/token`) |
| 7880 | LiveKit dev server |

</details>

<details>
<summary><b>Without Docker (development)</b></summary>

```bash
cd backend && uv sync && uv run uvicorn kahiye.api:app --port 8000   # API
cd backend && uv run python -m kahiye.agent dev                      # AI participant (needs a LiveKit server)
cd frontend && npm install && npm run dev                            # website on :3000
cd backend && uv run pytest                                          # 85 tests
```

Deployment (Render + LiveKit Cloud): see [DEPLOY.md](DEPLOY.md).

</details>

## 🗂️ Where things live

| Piece | Code |
|---|---|
| 🎙️ Agent (LiveKit worker) | [`agent.py`](backend/src/kahiye/agent.py) |
| 🧵 Consultation state machine | [`consultation.py`](backend/src/kahiye/consultation.py) |
| 🧠 Brain + LLM providers | [`brain.py`](backend/src/kahiye/brain.py), [`llm.py`](backend/src/kahiye/llm.py) |
| ⏸️ When to speak | [`policy.py`](backend/src/kahiye/policy.py) |
| 📋 Evidence-checked checklist | [`intake.py`](backend/src/kahiye/intake.py) |
| 🌐 Languages + routing | [`languages.yaml`](backend/src/kahiye/languages.yaml), [`routing.py`](backend/src/kahiye/routing.py), [`translator.py`](backend/src/kahiye/translator.py) |
| 🔌 API | [`api.py`](backend/src/kahiye/api.py) |
| 🖥️ Website | [`frontend/src/`](frontend/src) — Join, Call, Sample, read-aloud |

## 🛣️ What's next

- 📞 **Family joins from a keypad phone** — dial-in via LiveKit SIP + an Indian telephony provider
- 🇮🇳 **Live Bhojpuri** the moment Bhashini approves our API access
- ✅ **Confirm key answers back** with the patient before they enter the checklist
- 🏥 **Pilot** in 3 Ayushman Arogya Mandirs in Bihar, measured over 300 consultations

## 🏁 Hackathon entries

Kahiye is one product; each event's brief, research and submission live in [`hackathons/`](hackathons/README.md).

| Event | Status |
|---|---|
| [India Runs on Voice](hackathons/india-runs-on-voice-2026/) (Scaler × Wispr Flow, 2026) | Submitted (Round 2) |
| [Twilio Voice AI Hackathon](hackathons/twilio-voice-ai-2027/) (2027) | In progress: Kahiye on the phone, via ConversationRelay |

## 👥 Team

<table>
<tr>
<td align="center"><b>Russel Gandhi</b></td>
<td align="center"><b>Aadam Aftab Tamboli</b></td>
</tr>
</table>

<div align="center">

**Kahiye · कहिए — Har awaaz, doctor tak.**

</div>
