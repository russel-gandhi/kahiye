"""Twilio ConversationRelay: the TwiML that opens a relay session, and the WebSocket messages.

Docs: https://www.twilio.com/docs/voice/twiml/connect/conversationrelay
      https://www.twilio.com/docs/voice/conversationrelay/websocket-messages
"""

from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

# What a phone participant hears when Kahiye connects them, per language.
GREETINGS: dict[str, str] = {
    "en": "Hello, this is Kahiye. I'm connecting your consultation. Speak normally; I'll pass on what you say.",
    "hi": "नमस्ते, मैं कहिए हूँ। मैं आपकी डॉक्टर से बातचीत जोड़ रही हूँ। आराम से बोलिए, मैं आपकी बात आगे पहुँचाऊँगी।",
    "mr": "नमस्कार, मी कहिए. मी तुमचा डॉक्टरांशी संवाद जोडत आहे. नेहमीसारखे बोला, मी तुमचे म्हणणे पोहोचवेन.",
    "kn": "ನಮಸ್ಕಾರ, ನಾನು ಕಹಿಯೆ. ನಿಮ್ಮ ವೈದ್ಯರ ಜೊತೆ ಮಾತುಕತೆ ಜೋಡಿಸುತ್ತಿದ್ದೇನೆ. ಸಹಜವಾಗಿ ಮಾತನಾಡಿ, ನಿಮ್ಮ ಮಾತನ್ನು ತಲುಪಿಸುತ್ತೇನೆ.",
}

# Said to someone who rang the number and got the judge demo.
DEMO_GREETING = (
    "Hi, this is Kahiye. In this demo you are the doctor. Your patient, Sunita, is simulated by AI and "
    "speaks Hindi. I'll interpret both ways, keep her intake checklist, and speak up if something important "
    "hasn't been asked. Go ahead and ask her what's wrong."
)


def connect_twiml(ws_url: str, language: str, greeting: str) -> str:
    """TwiML that hands the call to our WebSocket through ConversationRelay.

    language: the ConversationRelay code ("hi-IN"). Twilio picks its default speech-to-text and
    voice for that language. partialPrompts lets us see that someone is speaking before they finish,
    so Kahiye never talks over them.
    """
    attrs = {
        "url": ws_url,
        "language": language,
        "welcomeGreeting": greeting,
        "welcomeGreetingInterruptible": "speech",
        "interruptible": "any",
        "partialPrompts": "true",
        "dtmfDetection": "true",
    }
    attr_text = " ".join(f"{k}={quoteattr(v)}" for k, v in attrs.items())
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f"<Response><Connect><ConversationRelay {attr_text}/></Connect></Response>"
    )


def say_twiml(text: str) -> str:
    """A plain spoken message, then hang up (used for refusals and errors)."""
    return f'<?xml version="1.0" encoding="UTF-8"?><Response><Say>{escape(text)}</Say><Hangup/></Response>'


def text(token: str, *, interruptible: bool = True, preemptible: bool = False) -> dict:
    """Speak one complete line on this leg."""
    return {"type": "text", "token": token, "last": True, "interruptible": interruptible, "preemptible": preemptible}


def end(reason: str = "") -> dict:
    return {"type": "end", "handoffData": reason}
