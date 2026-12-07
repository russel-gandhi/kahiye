# Kahiye: project rules

- The product lives in `backend/` and `frontend/`, and must not depend on any one hackathon. Event material goes in `hackathons/<event>-<year>/`.
- Never commit `.env`, API keys, Twilio credentials or phone numbers of real people. Keys come from environment variables only.
- `video-production/` and any `video-script.md` stay local. They are gitignored and were removed from git history on purpose.
- **Be honest in every demo, deck and README:**
  - Do not describe a feature as working unless it has been run.
  - Label dramatised or simulated content as such. Judge demo mode uses a *simulated* patient, and the call must say so.
  - Bhojpuri on the phone path falls back to Hindi, because ConversationRelay has no Bhojpuri. Say that plainly.
- Kahiye never diagnoses or suggests medicines. The doctor decides.
- Any endpoint that makes Twilio place calls must be protected (an admin token, or the rate-limited judge demo). That guards against toll fraud.
- Tests: `cd backend; uv run pytest`. Lint: `uv run ruff check .`.
