# Idea research: AI participant in a multi-party Indian call (24 Nov 2026)

## TL;DR
- **Keep it, but sharpen it.** "AI that translates a group call" is already a product (Google Meet, 63 languages, Oct 2026).
  "AI scribe for doctor + patient" is already a crowded Indian market (Eka Care, KiraDoc, CliniScribe...).
- **The gap:** the *3-party assisted teleconsult* that India's government system actually runs at scale
  (patient + CHO at the village centre + doctor at a hub), where the AI is an **active participant**
  (catches missed questions, re-asks in dialect, structures the case for the doctor), not a passive caption/scribe.
- **Drop the civic "gram sabha minutes" variant**: the govt tool SabhaSaar already does it (92k+ panchayats).

## 1. The real-world call already exists (and is huge)
- eSanjeevani has done **50 crore+ teleconsultations** (Sep 2026), **~2.5–3 lakh/day**, across 1.42 lakh+ Ayushman Arogya Mandir "spokes" and ~19.5k hubs. [newsonair](https://newsonair.gov.in/esanjeevani-achieves-milestone-of-50-cr-teleconsultations-from-across-the-country/), [digitalhealthnews](https://www.digitalhealthnews.com/esanjeevani-crosses-50-crore-teleconsultations-expands-into-specialist-care)
- The **AAM mode is provider-to-provider**: a Community Health Officer (CHO) sits with the patient at the spoke and calls a doctor at the hub. That is literally a multi-party call: patient, CHO, doctor, often a family member.
- **Language is a documented barrier:**
  - English-only design makes it hard for health workers to write proper histories; authors suggest vernacular voice + AI translation (Bhashini). [Lancet Regional Health SE Asia](https://www.thelancet.com/journals/lansea/article/PIIS2772-3682(24)00130-6/fulltext)
  - Non-users cite patients not understanding providers; tokens not in local language caused missed consults. [NHSRC 2025 report](https://nhsrcindia.org/sites/default/files/2025-09/Telemedicine%20Final%20Report%202025.pdf)
  - Interface lacks multilingual support, hurts CHOs with limited English. [Intelehealth policy brief 2026](https://intelehealth.org/wp-content/uploads/2026/09/eSanjeevani-policy-brief_Intelehealth.pdf)
  - ASHAs are overloaded; health workers unaware of the Hindi interface. [Huda et al. 2025](https://doi.org/10.1177/20552076251331874)
- A govt Bhashini pilot lets workers record histories in vernacular (reported, no evaluation found). [IMPRI](https://www.impriindia.com/insights/policy-update/esanjeevani-indias-national-telemedicine-initiative/) → **position as complementary to Bhashini, not competing.**

**Pitch number:** "3 lakh consultations a day, in an English-only system, for patients who speak Bhojpuri."

## 2. Competitors: what's taken, what's open

| Product | What it does | Why it's not us |
|---|---|---|
| Google Meet speech translation | Live translation, 63 languages, auto-detect (Oct 2026) | Passive; not on dial-in; needs paid plans; Hindi speech support unconfirmed, dialects (Bhojpuri etc.) unlikely. [Google](https://workspaceupdates.googleblog.com/2026/10/real-time-speech-translation-in-google-Meet-expands-to-63-languages-with-automatic-language-detection.html) |
| Telnyx multi-participant AI | Agent stays in a 3-way call, "skip turn" to stay quiet (Apr 2026) | Generic infra, no domain. [Telnyx](https://telnyx.com/release-notes/multi-participant-ai-voice-calls-ai-assistants) |
| AgentCall | AI joins Meet/Zoom/Teams, speaks on name/pauses | Office meetings, English. [GitHub](https://github.com/pattern-ai-labs/agentcall) |
| Eka Care EkaScribe, KiraDoc, CliniScribe, ScribeMed | Indian multilingual medical scribes | 2-party, passive notes, doctor-side. [EkaScribe](https://ekascribe.ai/), [KiraDoc](https://kiradoc.in/) |
| SabhaSaar (govt) | Gram sabha recording → minutes via Bhashini | Takes the civic-minutes idea. [PIB](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/sep/doc2025925646001.pdf) |

**Our differentiation (say this in the pitch):** active participant (intervenes), multi-party (3–4 people), dialect-first, outputs into the eSanjeevani workflow.

## 3. Technical feasibility

- **Biggest shortcut: don't diarize.** If each person joins from their own device (LiveKit room), every speaker is a separate audio track, so "who said what" is free. Diarization is only needed when 2 people share one phone (the CHO + patient case). LiveKit has a `MultiSpeakerAdapter` + Speechmatics diarization for that. [LiveKit diarization](https://docs.livekit.io/agents/models/stt/diarization/), [example](https://cdn.jsdelivr.net/gh/livekit/agents@main/examples/voice_agents/speaker_id_multi_speaker.py)
  - Gotcha: early multi-user agents only listened to the first participant. Use the multi-user transcriber pattern. [LiveKit forum](https://community.livekit.io/t/how-to-transcribe-all-participants-in-a-room-not-just-the-first-one/196)
- **Indic STT:** Sarvam `saaras` realtime WebSocket has a **codemix** mode (Hindi in Devanagari + English words). Diarization is **batch only**, which is another reason to use per-track audio. [Sarvam realtime](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/realtime-streaming), [Saaras](https://docs.sarvam.ai/api/getting-started/models/saaras)
  - Bhashini has a WebSocket ASR too (needs API key; pricing/quotas unverified). [Bhashini docs](https://dibd-bhashini.gitbook.io/bhashini-apis/websocket-asr-api)
  - Bhojpuri support: checked 24 Nov. See section 6.
- **When to speak (the hard bit):** multi-party turn-taking is an open research problem (ModeratorLM, Jun 2026; MP-Bench, Sep 2026). [arXiv 2606.13544](https://arxiv.org/abs/2606.13544v1), [arXiv 2609.13076](https://arxiv.org/pdf/2609.13076)
  - Hackathon-safe rule set: speak only when (a) addressed by name, or (b) it has a queued, high-value item (missed red-flag question, untranslated question) **and** there is ≥1.5s of silence. Cut audio instantly if anyone talks over it (same approach as AgentCall).

## 4. Proposed build (one flow)
1. LiveKit room: doctor (browser), CHO + patient (one phone), family member (phone). Agent joins.
2. Per-track Sarvam realtime STT (codemix) → transcript tagged by speaker.
3. LLM keeps a live intake checklist (complaint, duration, meds, red flags) and a "did this person understand?" check.
4. Agent intervenes using the rules above: re-asks in the patient's language, flags a missing question to the doctor.
5. End of call: structured case summary for the doctor + voice note in the patient's language for the family.

## 5. Open questions / risks
- Round 2 gives **one fixed problem statement** on 27 Nov. This is a Round 1 idea and a reusable core, not a guaranteed build.
- Bhojpuri/dialect ASR quality: unverified.
- Medical safety: the agent must never diagnose. It only asks questions, translates and summarises. Say this before judges ask.
- I couldn't read full texts of the Rajasthan studies (JMIR 2026, PMC12034945). Real quotes from CHOs would strengthen the pitch.

## 6. Language support check (24 Nov 2026)

| Language | Sarvam STT (saaras:v4) | Sarvam TTS (bulbul) | Bhashini ASR | Bhashini translation | Bhashini TTS |
|---|---|---|---|---|---|
| Hindi | yes | yes | yes | yes | yes |
| **Bhojpuri** | **no** | **no** | yes (`iisc/asr-bho-t4`, `iitm/asr-misc`, `bodhan/asr-transcribe-*`) | yes (`iiith/nmt-all`) | yes (`Bhashini/IISC/TTS`) |
| Maithili | yes | no | yes | yes | yes |
| Magahi / Chhattisgarhi | no | no | Chhattisgarhi only (`bodhan/asr-transcribe-flex`) | Magahi yes | yes (IISC) |

Sources: [Sarvam Saaras](https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras) (22 Eighth-Schedule languages + English; Bhojpuri isn't Eighth Schedule), [Sarvam Bulbul](https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul) (11 languages), [Bhashini models](https://dibd-bhashini.gitbook.io/bhashini-apis/available-models-for-usage).

**Decision: a hybrid stack.**
- **Sarvam** handles the fast, live path for Hindi/English/codemix speakers (doctor, CHO, son).
- **Bhashini** handles the Bhojpuri speaker (patient): ASR → translation → TTS.
- Bhashini also lists speaker diarization and *language* diarization ("All Languages"), which is useful for the shared-phone case.

**Risks:**
- **Bhashini API keys need manual approval by the DIBD team.** [Onboarding](https://dibd-bhashini.gitbook.io/bhashini-apis/pre-requisites-and-onboarding). Register now; don't wait for 27 Nov.
- Unknown whether the Bhashini **WebSocket** ASR serves the Bhojpuri models (the models list is for REST). If not, use short REST chunks (higher latency) for the patient track only.
- Bhojpuri accuracy is unbenchmarked here. AI4Bharat's Sruti paper (rural Bhojpuri women, Interspeech 2025) has open checkpoints and a benchmark set as a fallback. [Sruti](https://github.com/AI4Bharat/Sruti)
- Fallback demo language if Bhojpuri fails: **Maithili** (Bihar, works on both Sarvam STT and Bhashini).

## 7. Wispr Flow: no developer API to build on
- Flow is a dictation app for *you* (typing by voice into Cursor, Claude etc.). Pro = unlimited dictation, shared dictionary/snippets. No speech API for your product is listed. [Flow for Developers](https://wisprflow.ai/developers)
- A third-party page says Wispr's API docs carry a banner saying it isn't offering API access or taking new partners. Unverified on Wispr's site. [blipai](https://www.blipai.app/blog/wispr-flow-pricing)
- **How to use it for the hackathon:** build the whole thing by voice with Flow (the organisers' explicit ask) and record it. Use Sarvam/Bhashini inside the product.
