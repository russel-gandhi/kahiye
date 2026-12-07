"""Run the API with the phone path switched on but no real Twilio: for trying the phone dashboard
locally. Signature checks are off and the "public URL" is this machine, so scripts/fake_twilio_call.py
can play a caller over the real ConversationRelay socket. Never use these settings in production.

    cd backend; uv run python scripts/dev_phone_demo.py
"""

import os
from pathlib import Path

import uvicorn

os.chdir(Path(__file__).resolve().parents[2])  # the repo root, where your .env (LLM keys) lives

os.environ.update(
    TWILIO_ACCOUNT_SID="AC_dev_only",
    TWILIO_AUTH_TOKEN="dev-only",
    TWILIO_PHONE_NUMBER="+15550000000",
    PUBLIC_BASE_URL="http://127.0.0.1:8000",
    TWILIO_VALIDATE_SIGNATURES="false",
)

if __name__ == "__main__":
    uvicorn.run("kahiye.api:app", host="127.0.0.1", port=8000)
