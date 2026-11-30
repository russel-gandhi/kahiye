"""Kahiye Round 2 pitch deck (16:9 PDF). Judges read the text, so every point is real text."""
import sys

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

OUT = sys.argv[1]
W, H = 960, 540
M = 56
pdfmetrics.registerFont(TTFont("UI", r"C:\Windows\Fonts\segoeui.ttf"))
pdfmetrics.registerFont(TTFont("UIB", r"C:\Windows\Fonts\segoeuib.ttf"))

INK, MUTED, LINE = HexColor("#1B2430"), HexColor("#5B6573"), HexColor("#D9DEE4")
ACCENT, ACCENT_SOFT = HexColor("#1F5E4B"), HexColor("#E4F0EB")
WARM, WARM_SOFT = HexColor("#D9772E"), HexColor("#FBEBDD")
WHITE, GREY = HexColor("#FFFFFF"), HexColor("#F4F6F8")
TOTAL = 12


def wrap(text, font, size, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if pdfmetrics.stringWidth(t, font, size) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def para(c, text, x, y, width, font="UI", size=14, leading=None, color=INK):
    leading = leading or size * 1.35
    c.setFillColor(color)
    c.setFont(font, size)
    for line in wrap(text, font, size, width):
        c.drawString(x, y, line)
        y -= leading
    return y


def bullets(c, items, x, y, width, size=14, gap=6, dot=ACCENT):
    for it in items:
        c.setFillColor(dot)
        c.circle(x + 4, y + size * 0.32, 3, stroke=0, fill=1)
        y = para(c, it, x + 18, y, width - 18, size=size) - gap
    return y


def card(c, x, y, w, h, fill=ACCENT_SOFT):
    c.setFillColor(fill)
    c.roundRect(x, y, w, h, 10, stroke=0, fill=1)


def frame(c, n, kicker, title):
    c.setFillColor(WHITE)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setFillColor(ACCENT)
    c.rect(0, H - 6, W, 6, stroke=0, fill=1)
    c.setFont("UIB", 11)
    c.drawString(M, H - 50, kicker.upper())
    c.setFillColor(INK)
    c.setFont("UIB", 26)
    c.drawString(M, H - 84, title)
    c.setStrokeColor(LINE)
    c.line(M, 38, W - M, 38)
    c.setFillColor(MUTED)
    c.setFont("UI", 9)
    c.drawString(M, 22, "Kahiye  |  Har awaaz, doctor tak  |  India Runs on Voice, Round 2")
    c.drawRightString(W - M, 22, f"{n} / {TOTAL}")


def stat(c, x, y, w, h, big, small, fill=ACCENT_SOFT, col=ACCENT):
    card(c, x, y, w, h, fill)
    c.setFillColor(col)
    c.setFont("UIB", 30)
    c.drawString(x + 16, y + h - 44, big)
    para(c, small, x + 16, y + h - 66, w - 32, size=11.5, leading=14.5)


def table(c, x, y, cols, rows, size=11.5, header_fill=ACCENT, row_h=None):
    """rows[0] is the header. Each cell wraps; row height grows to fit."""
    cy = y
    for r, row in enumerate(rows):
        font = "UIB" if r == 0 else "UI"
        heights = [len(wrap(cell, font, size, w - 16)) for cell, w in zip(row, cols)]
        h = row_h or max(heights) * size * 1.3 + 12
        if r == 0:
            c.setFillColor(header_fill)
            c.rect(x, cy - h, sum(cols), h, stroke=0, fill=1)
        elif r % 2 == 0:
            c.setFillColor(GREY)
            c.rect(x, cy - h, sum(cols), h, stroke=0, fill=1)
        cx = x
        for cell, w in zip(row, cols):
            para(c, cell, cx + 8, cy - size - 5, w - 16, font=font if not (r and cx == x) else "UIB",
                 size=size, leading=size * 1.3, color=WHITE if r == 0 else INK)
            cx += w
        cy -= h
    return cy


c = canvas.Canvas(OUT, pagesize=(W, H))
c.setTitle("Kahiye - pitch deck (India Runs on Voice, Round 2)")
c.setAuthor("Russel Gandhi, Aadam Aftab Tamboli")
c.setSubject("Voice AI participant for multilingual teleconsultations in India")

# 1 Title
c.setFillColor(ACCENT)
c.rect(0, 0, W, H, stroke=0, fill=1)
c.setFillColor(WHITE)
c.setFont("UIB", 60)
c.drawString(M, 360, "Kahiye")
c.setFillColor(WARM)
c.rect(M, 340, 64, 6, stroke=0, fill=1)
c.setFillColor(WHITE)
c.setFont("UI", 26)
c.drawString(M, 296, "Har awaaz, doctor tak. Every voice reaches the doctor.")
para(c, "A voice AI that joins India's teleconsultations as one more participant. Patient, health worker, "
        "doctor and family each speak their own language; Kahiye makes sure nothing is lost in translation "
        "and nothing important goes unasked.", M, 240, 800, size=16, color=WHITE)
c.setFont("UI", 12)
c.setFillColor(HexColor("#D5EDE4"))
c.drawString(M, 70, "Healthcare access track  |  Russel Gandhi and Aadam Aftab Tamboli  |  github.com/russel-gandhi/kahiye")
c.showPage()

# 2 Problem
frame(c, 2, "The problem", "The patient is in the room, but not in the conversation")
sw = (W - 2 * M - 3 * 14) / 4
for i, (big, small, warm) in enumerate([
    ("5 crore+", "people speak Bhojpuri as their mother tongue (Census 2011), yet the census counts them as Hindi speakers", False),
    ("~2 min", "average primary-care consultation in India (BMJ Open, 67-country review)", False),
    ("2.5-3 lakh", "eSanjeevani government teleconsultations every day", False),
    ("93%", "of eSanjeevani consultations are assisted: health worker + patient + doctor on one call", True),
]):
    stat(c, M + i * (sw + 14), 300, sw, 128, big, small, WARM_SOFT if warm else ACCENT_SOFT, WARM if warm else ACCENT)
bullets(c, [
    "A woman in rural Bihar describes chest pain in Bhojpuri. A health worker half-translates it, in a rush, into an "
    "English-first system. The doctor decides in two minutes on half a history.",
    "Questions about current medicines and allergies are routinely skipped. Nobody writes down what was actually said.",
    "The son in another city, who knows her medicines, is not on the call. He has a keypad phone, not a smartphone.",
    "Today's speech AI does not even support Bhojpuri. India's leading speech API covers the 22 scheduled languages only.",
], M, 266, W - 2 * M, size=13.5, gap=5)
c.setFont("UI", 8.5)
c.setFillColor(MUTED)
c.drawString(M, 46, "Sources: Lok Sabha reply on Census 2011 (2021); Irving et al., BMJ Open 2017; MoHFW eSanjeevani update (Oct 2026); "
                    "Oxford Open Digital Health via ICTworks; Sarvam API docs.")
c.showPage()

# 3 Users
frame(c, 3, "Who it is for", "Four people on every call, and how many of them there are")
rows = [
    ["User", "Their situation today", "How many"],
    ["Patients", "Speak only their mother tongue; heard through someone else's translation", "~2.5-3 lakh assisted teleconsultations a day on eSanjeevani alone"],
    ["Health workers (CHOs, ASHAs)", "Act as interpreter, note-taker and caregiver at once", "1.4 lakh+ Ayushman Arogya Mandir health centres"],
    ["Hub doctors", "Decide in ~2 minutes from an incomplete, English-only history", "~19,500 eSanjeevani hub hospitals"],
    ["Families", "Shut out unless they own a smartphone and the app", "Crores of Indians still use keypad phones"],
]
y = table(c, M, H - 112, [190, 380, 278], rows, size=12)
para(c, "Addressable market: every assisted teleconsultation in India (50 crore+ done so far on eSanjeevani), "
        "then private telemedicine, hospital OPDs serving migrant workers, and any clinic where doctor and patient "
        "don't share a language. First wedge: Bhojpuri, Maithili and Hindi speakers in Bihar and eastern UP.",
     M, y - 26, W - 2 * M, size=13.5)
c.showPage()

# 4 Solution
frame(c, 4, "The solution", "An AI that joins the call as one more participant")
cw = (W - 2 * M - 14) / 2
for i, (t, s, warm) in enumerate([
    ("Knows who said what", "Each person joins from their own device, so every sentence is tied to a speaker, a role and a language, even with mid-sentence switching.", False),
    ("Everyone reads in their own language", "Live captions translated for each listener, and read aloud to patients who can't read. The original words are always kept.", False),
    ("Keeps a live intake checklist", "Complaint, duration, medicines, allergies, warning signs. Every value links to the exact line it came from.", False),
    ("Speaks only when it matters", "Re-asks a misunderstood question in the listener's language. Reminds the doctor of an unasked question before the call ends. Answers 'Kahiye, ...'", True),
]):
    x, y0 = M + (i % 2) * (cw + 14), 300 - (i // 2) * 128
    card(c, x, y0, cw, 114, WARM_SOFT if warm else ACCENT_SOFT)
    c.setFillColor(WARM if warm else ACCENT)
    c.setFont("UIB", 16)
    c.drawString(x + 18, y0 + 84, t)
    para(c, s, x + 18, y0 + 60, cw - 36, size=12.5, leading=16)
card(c, M, 56, W - 2 * M, 96, GREY)
para(c, "Why voice comes first: the patient may not read any language the system supports, the health worker's hands "
        "are with the patient, the doctor is on a call, and the son's phone can only make calls. Voice is the only "
        "interface all four already share. Kahiye never diagnoses or prescribes; it listens, asks, translates and "
        "summarises, and the doctor decides.", M + 18, 128, W - 2 * M - 36, size=13)
c.showPage()

# 5 How it works
frame(c, 5, "How it works", "One consultation, many languages, one shared timeline")
steps = [
    ("Speak", "Each participant joins a LiveKit room; one audio track each"),
    ("Recognise", "Sarvam saaras:v4 streaming speech-to-text with language detection; Bhashini for Bhojpuri"),
    ("Remember", "Each turn stored with speaker, role, language, original text and translations"),
    ("Translate", "Mayura (English to Indian), sarvam-translate (Indian to Indian), Bhashini (Bhojpuri)"),
    ("Decide", "Gemini reads the English timeline in batches: checklist updates, re-asks, reminders"),
    ("Speak up", "Sarvam Bulbul voice in the listener's language, only at a pause; stops if interrupted"),
]
bw = (W - 2 * M - 5 * 10) / 6
for i, (t, s) in enumerate(steps):
    x = M + i * (bw + 10)
    card(c, x, 270, bw, 148, WARM_SOFT if i == 5 else ACCENT_SOFT)
    c.setFillColor(WARM if i == 5 else ACCENT)
    c.setFont("UIB", 14)
    c.drawString(x + 12, 392, t)
    para(c, s, x + 12, 370, bw - 24, size=10.5, leading=13.5)
bullets(c, [
    "Rules decide when Kahiye may talk: at least 1.5 s of silence, at most one unprompted interruption every 30 s, "
    "never the same reminder twice. A speaking AI that talks too much is worse than none.",
    "Trust by design: every checklist value and summary point must cite real transcript lines, or it is thrown away. "
    "A bad AI reply can never overwrite good data.",
    "Low cost by design: the LLM is called once per batch of turns, not per sentence, with a hard cap per consultation "
    "and the last call reserved for the summary. A 10-minute call uses roughly 10-15 requests.",
], M, 238, W - 2 * M, size=13, gap=5)
c.showPage()

# 6 Demo flow
frame(c, 6, "The core flow", "What the prototype does, end to end")
bullets(c, [
    "The patient says in Hindi: 'I have had chest pain for 3 days; it gets worse on the stairs.' Kahiye transcribes it "
    "live and the doctor reads it in English, with the original kept.",
    "The doctor says in English: 'Please get an ECG done. Take care.' The patient reads it in Hindi.",
    "The checklist has filled complaint and duration from the conversation, each cited to its line, but medicines and "
    "allergies are still empty.",
    "Kahiye speaks up at the pause: 'Doctor, we haven't asked about the current medicines and allergies yet.' "
    "The patient sees the same line in Hindi.",
    "End of call: a short case summary for the doctor, each point citing its transcript lines, and a plain-language "
    "next-steps note for the family in their own language, with a voice version.",
], M, H - 120, W - 2 * M, size=14, gap=8)
card(c, M, 56, W - 2 * M, 80, ACCENT_SOFT)
para(c, "Verified with real services: a scripted live-room test plays generated Hindi and English speech into a real "
        "room and checks that Kahiye transcribes, translates and speaks up. A keyless sample consultation (Bhojpuri, "
        "Hindi, English) shows the full flow without any API keys.", M + 18, 112, W - 2 * M - 36, size=12.5)
c.showPage()

# 7 What's built
frame(c, 7, "What we built", "A working prototype, honest about what is and isn't live")
rows = [
    ["Area", "Status"],
    ["Multi-party live room (LiveKit), one transcript stream per speaker", "Working; tested end to end with real speech"],
    ["Join from any smartphone or laptop browser via an invite link, no app to install", "Working (live link deployed)"],
    ["Live captions + translation: Hindi, English, Kannada, Gujarati, Marathi", "Working (Sarvam)"],
    ["Intake checklist with cited evidence; missed-question reminder; re-asks", "Working (Gemini, batched); reminder also works with no LLM"],
    ["Kahiye's voice in the listener's language, with barge-in", "Working (Sarvam Bulbul)"],
    ["Read aloud for patients who can't read: others' lines spoken in their language, on their device only", "Built (new): Hindi, English, Kannada, Gujarati, Marathi; mic muted while reading"],
    ["End-of-call doctor summary + family note", "Working; family voice note in Hindi/English/Kannada/Gujarati/Marathi"],
    ["Bhojpuri speech, translation and voice", "Built for Bhashini; waiting for Bhashini API approval. Shown in the sample"],
    ["Family joining from a keypad phone (phone dial-in)", "Next: LiveKit SIP + an Indian telephony provider"],
]
table(c, M, H - 108, [470, 378], rows, size=12)
c.setFillColor(MUTED)
c.setFont("UI", 11)
c.drawString(M, 54, "Stack: Python (FastAPI, livekit-agents), React + TypeScript, Docker Compose. 85 automated tests. Starts with no keys.")
c.showPage()

# 8 Dependencies and risks
frame(c, 8, "What it depends on", "Every dependency, its cost risk, and what we do if it fails")
rows = [
    ["Service", "Used for", "Cost / availability risk", "If it gets costly or stops"],
    ["Sarvam AI", "Speech-to-text, translation, voice (5 languages)", "Paid per use after starter credits", "Bhashini (government, free for proofs of concept) offers the same three steps and our adapter for it is built; meanwhile captions show 'key not set' instead of crashing"],
    ["Bhashini", "Bhojpuri speech, translation, voice", "Free for PoC; production needs a paid plan; access needs approval", "Fall back to Hindi voice for Bhojpuri listeners; Maithili via Sarvam"],
    ["Google Gemini", "Checklist, re-asks, summaries", "Free tier is small (~500 requests/day on Flash-Lite)", "One setting switches to Groq (free); calls batched and capped; reminders work with no LLM"],
    ["LiveKit Cloud", "Real-time rooms, agent hosting", "Free plan limits sessions and minutes", "LiveKit is open source: self-host the same server (we already run it locally in Docker)"],
    ["Render", "Website + API hosting", "Free tier sleeps when idle", "Any Docker host; the image is host-agnostic"],
]
table(c, M, H - 108, [120, 190, 230, 308], rows, size=11)
c.showPage()

# 9 Launch plan
frame(c, 9, "Launch plan", "How we reach the first users, then grow")
half = (W - 2 * M - 20) / 2
card(c, M, 170, half, 240, ACCENT_SOFT)
c.setFillColor(ACCENT)
c.setFont("UIB", 16)
c.drawString(M + 18, 382, "First users (next 3 months)")
bullets(c, [
    "Pilot in 3 Ayushman Arogya Mandirs in Bihar with the district's eSanjeevani hub: Bhojpuri, Maithili, Hindi.",
    "Measure 300 consultations before and after Kahiye.",
    "Work through the state National Health Mission and health NGOs already running assisted telemedicine.",
    "Free for patients and health workers during the pilot.",
], M + 18, 352, half - 36, size=12.5, gap=5)
card(c, M + half + 20, 170, half, 240, WARM_SOFT)
c.setFillColor(WARM)
c.setFont("UIB", 16)
c.drawString(M + half + 38, 382, "Growth")
bullets(c, [
    "Integrate with eSanjeevani via Bhashini, India's own language stack, so states can switch it on.",
    "Add languages by configuration: each new language is one entry in a file, no code changes.",
    "Private telemedicine and hospital OPDs serving migrant workers (e.g. Bihar to Bengaluru).",
    "Revenue: per-consultation fee to states and providers, never charged to patients.",
], M + half + 38, 352, half - 36, size=12.5, gap=5, dot=WARM)
card(c, M, 64, W - 2 * M, 78, GREY)
para(c, "Why a government pilot first: 93% of eSanjeevani calls already run in the assisted format Kahiye is built for, "
        "and Bhashini is the state's own language platform, so Kahiye builds on tools the government already runs.",
     M + 18, 118, W - 2 * M - 36, size=13)
c.showPage()

# 10 Impact metrics
frame(c, 10, "How we'll know it works", "Pilot targets (goals, not results yet)")
rows = [
    ["Signal", "Target"],
    ["Consultations where current medicines and allergies are recorded", "Rise from baseline to 90%+"],
    ["Patients who can repeat the doctor's next steps in their own language", "Rise to 80%+ (checked by the health worker)"],
    ["Added consultation time", "Under 1 minute on average"],
    ["Doctors rating the case summary useful", "4 out of 5 or higher"],
    ["Bhojpuri speech recognition accuracy", "Measured on every call; published target before scaling"],
]
y = table(c, M, H - 108, [520, 328], rows, size=12.5)
para(c, "Main risk: a mistranslated symptom could mislead a doctor. Our limits: the original words are always shown, "
        "the next version will confirm key answers back with the patient, Kahiye never diagnoses or prescribes, and a language only goes "
        "live once its accuracy is measured.", M, y - 30, W - 2 * M, size=13.5)
c.showPage()

# 11 Team
frame(c, 11, "Team", "The people building Kahiye")
for i, (name, initials) in enumerate([("Russel Gandhi", "RG"), ("Aadam Aftab Tamboli", "AT")]):
    x = (W - (2 * 300 + 40)) / 2 + i * 340
    card(c, x, 170, 300, 210, ACCENT_SOFT if i == 0 else WARM_SOFT)
    c.setFillColor(ACCENT if i == 0 else WARM)
    c.circle(x + 150, 310, 40, stroke=0, fill=1)
    c.setFillColor(WHITE)
    c.setFont("UIB", 24)
    c.drawCentredString(x + 150, 302, initials)
    c.setFillColor(INK)
    c.setFont("UIB", 18)
    c.drawCentredString(x + 150, 224, name)
c.setFillColor(MUTED)
c.setFont("UI", 12.5)
c.drawCentredString(W / 2, 110, "Built by voice with Wispr Flow for the India Runs on Voice hackathon (Scaler x Wispr Flow).")
c.showPage()

# 12 Close
c.setFillColor(ACCENT)
c.rect(0, 0, W, H, stroke=0, fill=1)
c.setFillColor(WHITE)
c.setFont("UIB", 40)
c.drawString(M, 330, "Every voice should reach the doctor.")
para(c, "Kahiye turns the consultation India already runs millions of times into one where every participant is "
        "heard in their own language, and nothing important goes unasked.", M, 280, 800, size=17, color=WHITE)
c.setFillColor(WARM)
c.rect(M, 190, 64, 6, stroke=0, fill=1)
c.setFillColor(HexColor("#D5EDE4"))
c.setFont("UI", 13)
c.drawString(M, 160, "Code: github.com/russel-gandhi/kahiye   |   Run: docker compose up, then open localhost:3000")
c.showPage()

c.save()
print("wrote", OUT)
