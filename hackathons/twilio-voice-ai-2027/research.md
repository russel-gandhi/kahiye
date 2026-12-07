# Twilio Voice AI Hackathon: research

Researched on 7 Dec 2026. Each line links its source. "Unverified" marks anything we could not confirm.

## Past winners and the pattern

| Event | Winner | Twilio product |
|---|---|---|
| [DEV Twilio Challenge, Jun 2024](https://dev.to/devteam/congrats-to-the-twilio-challenge-winners-2b1n) | **Overall: HealthLingo**, a multilingual doctor–patient consultation tool on WhatsApp | WhatsApp + LLM |
| Same event | "Recycling comes to WhatsApp"; Xpenser; "Dungeons and Twilio", an AI dungeon master | WhatsApp, Gemini |
| [AI Startup Searchlight 2025](https://www.twilio.com/en-us/blog/company/news/startup-searchlight-2025-winners) | Of the 20 honorees, about 13 are voice AI and about 6 are healthcare (OhMD, Neru Health, CareForce, Insight Health, Curans …) | Voice / ConversationRelay |

**Pattern:**
- **Healthcare plus multilingual** won the only recent top prize, and it matches what Twilio is promoting right now.
- **The risk:** a "translation hotline" is an obvious idea. Twilio even has [a tutorial for one](https://www.twilio.com/en-us/blog/developers/tutorials/product/real-time-voice-translation-python-fastapi-conversationrelay).
- **Kahiye has to stand out on what goes beyond translation:**
  - several people on separate phone calls in one consultation
  - outbound calls to keypad phones
  - noticing what has not been asked yet

## What Twilio is pushing (2025–26)

- **Agent Connect** became generally available on 6 May 2026 and is the "recommended start" ([launch](https://www.twilio.com/en-us/blog/products/launches/agent-connect)). **It is not HIPAA-eligible** ([docs](https://www.twilio.com/docs/conversations/agent-connect)).
- **ConversationRelay** is HIPAA- and PCI-eligible when a BAA is signed. That is the deciding reason for a health product: it is why Kahiye uses ConversationRelay.
- **The [Voice AI reference architecture](https://www.twilio.com/en-us/blog/developers/best-practices/voice-ai-agent-reference-architecture)** (25 Nov 2026):
  - About 1.1 s from the caller's mouth to their ear. "Silence is failure."
  - Stream tokens.
  - Use filler phrases during slow tools.
  - Keep identity and payment steps deterministic.
  - Hand off with a reason and a summary.
  - Evaluate on about 20 real calls.
- **Multilingual:**
  - [Flux code-switching](https://www.twilio.com/en-us/changelog/conversation-relay-now-supports-deepgram-flux---new-features)
  - [Automatic language detection](https://www.twilio.com/en-us/changelog/conversationrelay-now-supports-a-configuration-for-automatic-lan)
  - [Multilingual agents post](https://www.twilio.com/en-us/blog/insights/multilingual-ai-agents)
- **Healthcare:**
  - [Docplanner "Noa"](https://www.twilio.com/en-us/press/releases/docplanner-expands-patient-access-with-voice-ai-agent-powered-by)
  - [OhMD "Nia"](https://customers.twilio.com/en-us/ohmd0)
  - [Patient scheduling tutorial](https://www.twilio.com/en-us/blog/developers/tutorials/integrations/patient-appointment-scheduling-agent-twilio-bluejay)

## ConversationRelay facts we build on

Sources: [WebSocket messages](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages), [TwiML](https://www.twilio.com/docs/voice/twiml/connect/conversationrelay), [voice configuration](https://www.twilio.com/docs/voice/conversationrelay/voice-configuration).

**Messages Twilio sends us:**
- `setup`
- `prompt` (voicePrompt, lang, last)
- `interrupt` (utteranceUntilInterrupt)
- `dtmf`
- `error`

**Messages we send Twilio:**
- `text` (token, last, lang, interruptible, preemptible)
- `play`
- `language`
- `end`

**Languages:**

| Language | Text-to-speech | Speech-to-text | Status |
|---|---|---|---|
| hi-IN, en-IN | ElevenLabs | Deepgram nova-3 | Supported by default |
| mr-IN, kn-IN | Google | Google | Supported by default |
| gu-IN | — | — | Not listed; needs a test call |
| Bhojpuri | — | — | Not supported; phone calls fall back to Hindi |

- You can switch language mid-call with `<Language>` plus a `language` message.
- **Interruptions:** `interruptible` and `interruptSensitivity`. On barge-in we get an `interrupt` message.
- **Latency targets:** LLM first token in about 375 ms (750 ms at most), speech-to-text about 350 ms, text-to-speech first byte about 100 ms ([guide](https://www.twilio.com/en-us/blog/developers/best-practices/guide-core-latency-ai-voice-agents)).
- **Cost:** $0.07/min for ConversationRelay, plus normal voice minutes ([pricing](https://www.twilio.com/en-us/products/conversational-ai/pricing)).
- **More than one person on a call:** you can add a TwiML App as a Conference participant ([changelog](https://www.twilio.com/en-us/changelog/added-support-of-adding-a-twiml-app-directly-to-a-conference)). It hears the mixed audio, so you lose who said what. **Kahiye instead gives each person their own call leg** with their own ConversationRelay session, so every line stays tied to its speaker.

## India

- You can't buy a normal Indian number. Only +91 toll-free numbers exist, and only callers inside India can reach those ([regulatory](https://www.twilio.com/en-us/guidelines/in/regulatory)).
- **Calls to Indian mobiles must come from a non-Indian number.** Get consent first, and enable India in Voice Geo Permissions ([voice guidelines](https://www.twilio.com/en-us/guidelines/in/voice)).
- Cost: about $0.05/min to a mobile ([pricing](https://www.twilio.com/en-us/voice/pricing/in)).
- **So Kahiye calls the patient from a US number.** The patient pays nothing.
