# Deploying Kahiye (live link)

Two free services:

| Piece | Where | Why |
|---|---|---|
| Real-time rooms + the AI agent | **LiveKit Cloud** (free Build plan) | Managed WebRTC, and it hosts the agent worker, which free web hosts don't run |
| Website + API | **Render** (free web service, Docker) | One service serves both, so the browser talks to one HTTPS origin (the microphone needs HTTPS) |

## 1. LiveKit Cloud project
1. Sign up at https://cloud.livekit.io and create a project.
2. From **Settings → Keys**, note the **WebSocket URL** (`wss://….livekit.cloud`), **API key** and **API secret**.

## 2. Deploy the agent to LiveKit Cloud
```powershell
winget install LiveKit.LiveKitCLI
lk cloud auth
cd backend
lk agent create --secrets-file ../.env
```
- LiveKit builds `backend/Dockerfile` on its servers.
- `--secrets-file ../.env` uploads your keys (Sarvam, Gemini, Bhashini) as agent secrets. LiveKit Cloud injects `LIVEKIT_URL`, `LIVEKIT_API_KEY` and `LIVEKIT_API_SECRET` itself.
- Later updates: `lk agent deploy` (code) or `lk agent update-secrets --secrets-file ../.env` (keys).

## 3. Website + API on Render
1. Sign up at https://render.com with GitHub, then **New → Web Service** → pick this repo.
2. Language/runtime **Docker**, Dockerfile path `./Dockerfile` (repo root), instance type **Free**, health check path `/api/health`.
3. Environment variables:

| Key | Value |
|---|---|
| `LIVEKIT_URL` | your `wss://….livekit.cloud` URL |
| `LIVEKIT_PUBLIC_URL` | the same URL |
| `LIVEKIT_API_KEY` | from step 1 |
| `LIVEKIT_API_SECRET` | from step 1 |
| `SARVAM_API_KEY` | your Sarvam key (for the family voice note) |
| `GEMINI_API_KEY` | your AI Studio key (only shown as status; the agent does the thinking) |
| `BHASHINI_USER_ID`, `BHASHINI_API_KEY`, `BHASHINI_PIPELINE_ID` | once Bhashini approves you |

4. Deploy. Your link is `https://<service-name>.onrender.com`.

## Notes
- Render's free web services sleep when idle; the first visit after a while takes ~30–60 s. Open the link a minute before a demo.
- LiveKit free plan limits: see https://docs.livekit.io/deploy/admin/quotas-and-limits/
- Local development is unchanged: `docker compose up` (see README).
