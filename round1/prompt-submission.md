Build a working web prototype of Kahiye ("Har awaaz, doctor tak" / every voice reaches the doctor): a voice AI that joins a multilingual medical teleconsultation in India as one more participant.

Context: In India's village teleconsultations, a health worker sits with the patient and calls a doctor at a hub hospital. The patient may speak only Bhojpuri, the doctor English, and a family member Hindi. Kahiye listens to everyone, shows each person the conversation in their own language, keeps a live medical intake checklist, and speaks up only when something important is lost or missed. It never diagnoses or prescribes.

Tech:
• React + TypeScript frontend, mobile-friendly, installable as a PWA, large text and buttons.
• A small backend (server functions) that holds all API keys as secrets. Never put keys in frontend code.
• Speech-to-text: Sarvam AI saaras:v4 with language auto-detection.
• Translation: Sarvam mayura:v1 when one side is English; sarvam-translate:v1 for Indian language to Indian language.
• Text-to-speech: Sarvam bulbul:v4-flash.
• Bhojpuri (marked "experimental"): Sarvam doesn't support it, so route Bhojpuri speech-to-text, translation and text-to-speech through the Bhashini API (bhashini.gov.in, language code "bho") from the backend. Bhashini needs a pipeline config call first, then compute calls; cache the config. If Bhashini fails, fall back to Hindi.
• An LLM for the intake checklist and Kahiye's decisions.
• Languages: Bhojpuri, Hindi, English, Kannada, Gujarati, Marathi. Keep the language list in one config file (name, codes, provider for each step) so more languages can be added without code changes.

Screen 1: Join consultation
• Fields: your name, your role (Doctor / Health worker / Patient / Family member), your language (default "Auto-detect"; Bhojpuri must be picked manually).
• "Start new consultation" creates a room with a short code; "Join" takes a code.
• Demo mode: one device can add all participants and switch the active speaker with a tap, so the whole flow can be shown on a single laptop.

Screen 2: Live consultation
• Participant tiles with name, role and language. The tile of whoever is speaking glows.
• A big hold-to-talk microphone button. When released, send the audio to speech-to-text and add the turn to the conversation.
• Conversation feed: each turn shows speaker, role, time and text translated into MY language, with an "original" toggle that reveals what was actually said and the detected language.
• Kahiye appears as its own participant tile with a distinct colour and a "speaking" animation.

Screen 3 (side panel): Intake checklist
• Items: main complaint, duration, current medicines, allergies, warning signs, past conditions.
• Each item fills automatically from the conversation and shows which turn it came from (tap to jump to that turn).
• Unfilled important items are listed under "Not asked yet".

Kahiye's behaviour (the core of the product):
• After every turn, update the checklist with the LLM using the full conversation, in English, with original text kept.
• Kahiye speaks only when:
  1. someone addresses it ("Kahiye, what did she say about the fever?"): it answers in that person's language;
  2. a question was asked but the answer shows the listener didn't understand: it re-asks in the listener's language;
  3. the doctor says something that sounds like closing ("Okay, take care") while an important item is still under "Not asked yet": it says, in the doctor's language, "Doctor, we haven't asked about her current medicines."
• When Kahiye speaks, play its audio and add its line to the feed like any other participant.
• Never more than one Kahiye interruption every 30 seconds.
• Safety: Kahiye must never suggest a diagnosis, medicine or dose. If asked, it replies "That's for the doctor to decide."

Screen 4: After the call
• Doctor summary: the filled checklist plus a 5-line case summary in English, every point linked to its source turn.
• Family note: a short plain-language summary of next steps in the patient's language, with "Play" (spoken audio) and "Copy" buttons.
• Full transcript export showing original and translated text side by side.

"Add family member by phone" button: in this prototype, show a dialing animation and add a "Phone participant" tile that uses the demo-mode speaker switch. Label it "Phone dial-in: coming soon".

Sample data: a "Load sample consultation" button that plays a scripted 8-turn conversation (patient in Bhojpuri with chest pain when climbing stairs, health worker in Hindi, doctor in English, son joining by phone in Hindi) so the checklist, the missed-medicines alert and the summaries can be demonstrated without microphones or API keys.

Design: calm, clinical, warm. White background, one accent colour, readable Devanagari and Kannada fonts, no clutter. Kahiye's colour is distinct from all human participants.
