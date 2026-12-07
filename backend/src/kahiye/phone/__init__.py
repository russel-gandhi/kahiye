"""Kahiye on the phone: every participant is their own Twilio call leg with its own
ConversationRelay session (speech-to-text, text-to-speech and barge-in in their language).
PhoneConsult joins the legs into one consultation and reuses the same brain as the web app."""
