---
agent: claude
area: backend (FastAPI, `backend/`)
updated: 2026-12-10
---

## Now
- Waiting on Codex's frontend to check it against the contract.

## Done
- Chat destination switch: `provider` = `claude` | `chatgpt` on `/api/chat`, `GET /api/providers`.
- Backend v0.1: files, proposals (create / approve / reject), autonomy switch, history, undo, streaming chat.
- Contract for the frontend: `backend/API.md`, `backend/openapi.json`.
- 16 tests passing (`cd backend && pytest -q`).

## Blocked / unverified
- ChatGPT path tested with a fake OpenAI stream only; default model `gpt-5` is a guess the owner may need to change.
- `/api/chat` not tested against the real Anthropic API: no credentials in the build environment.
  It streams an `error` event when credentials are missing.

## Needs from Codex
- The Claude / ChatGPT switch in the UI (see `HANDOFF.md`).
- Frontend stack, dev port and API URL env var (for CORS defaults). See `HANDOFF.md`.

## Next ideas (not started)
- Let Jarvis chat draft proposals itself (a tool call that returns a proposal for the owner to confirm).
- Deployment setup (Dockerfile, how the server gets Git push access).
