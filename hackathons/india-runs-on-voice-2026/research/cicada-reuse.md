# What to reuse from wquguru/cicada (read 27 Nov 2026)

Repo: https://github.com/wquguru/cicada (Apache-2.0). Read: `linux/cicada/core/{speakers,segmenter,correction,notes}.py`.
**Rule:** copied code keeps the Apache-2.0 header + attribution; the WeSpeaker model needs CC BY 4.0 attribution.

| Module | What it does | Verdict | Effort |
|---|---|---|---|
| `speakers.py`: `VoiceClusterer` | Groups 256-d voiceprints online: join the closest voice if cosine ≥ 0.5; start a new voice only for a line ≥ 2 s unlike all others; never relabel old lines | **Copy** (~35 lines pure Python) | 30 min |
| `speakers.py`: `Voiceprints` | WeSpeaker ResNet34-LM via a custom C lib (`native/voiceprint.c`, ctypes) + 13 MB weights | **Don't copy.** Their binary format needs their native build. Use WeSpeaker's official ONNX + `onnxruntime` for the same model | 1–2 h |
| `speakers.py`: `Namer` + `read()` | LLM names `说话人N` from the transcript; **rejects a name unless the cited evidence line is within 2 lines of that voice speaking** | **Adapt the idea**: name *roles* (doctor / CHO / patient / family) instead of people | 1 h |
| `notes.py` | Live notes every 45 s, final rewrite at end | **Adapt the prompt pattern, rewrite the engine** (tied to their Ling client + store) | 2–3 h |
| `correction.py` | LLM proposes misheard-word fixes; deterministic gate decides | **Idea only.** Phonetics are Chinese pinyin. For us: Sarvam keyterm prompting (≤50 terms) is cheaper | skip |
| `segmenter.py` | Loudness VAD + noise/hum/rumble filters | **Skip.** LiveKit ships Silero VAD + turn detection. Keep the lesson: ASR invents sentences from fan/hum noise, so drop low-confidence lines from very short segments | skip |

## The 4 ideas worth stealing
1. **Evidence line IDs.** Every transcript line is sent as `[L12 03:41 Doctor] ...` and every note item must cite `"evidence": ["L12"]`. That gives (a) clickable "jump to where it was said" in the UI, (b) a cheap hallucination check: drop items whose evidence lines don't exist. For a medical summary, this is the trust story to tell judges.
2. **Validate LLM guesses against the evidence.** `read()` throws out a speaker name if the cited line isn't next to that voice. The same check works for "Speaker 2 is the patient".
3. **Freeze old sections, only rewrite the latest.** Their live reply grew with the meeting until it hit max_tokens around an hour in. They fixed it by only returning the last 2 topics. Our intake checklist: freeze filled fields, update only open ones.
4. **A bad reply never replaces good notes.** Parse failure or wrong language → keep the previous version.

## Adapted intake schema (our version of their notes JSON)
```json
{"chief_complaint": {"text": "...", "evidence": ["L4"]},
 "duration": {...}, "current_medicines": {...}, "allergies": {...},
 "red_flags": [{"text": "chest pain on exertion", "evidence": ["L9"]}],
 "not_yet_asked": ["current medicines", "diabetes history"],
 "roles": {"1": "doctor", "2": "CHO", "3": "patient"}}
```
`not_yet_asked` is what drives the agent's interventions: it's the bridge from "notes" to "participant".

## Caveats
- Clusterer thresholds were tuned on **AMI** (English meeting-room audio). Rural 8 kHz phone audio will need re-tuning. Test with real recordings early.
- Only needed when 2+ people share one phone (CHO + patient). Per-device LiveKit tracks give speaker identity for free.
