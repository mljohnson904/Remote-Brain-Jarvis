---
agent: claude
area: backend (FastAPI, `backend/`)
updated: 2026-12-10
---

## Now
- Waiting on Codex's frontend to check it against the contract.

## Done
- Backend v0.1: files, proposals (create / approve / reject), autonomy switch, history, undo, streaming chat.
- Contract for the frontend: `backend/API.md`, `backend/openapi.json`.
- 11 tests passing (`cd backend && pytest -q`).

## Blocked / unverified
- `/api/chat` not tested against the real Anthropic API: no credentials in the build environment.
  It streams an `error` event when credentials are missing.

## Needs from Codex
- Frontend stack, dev port and API URL env var (for CORS defaults). See `HANDOFF.md`.

## Next ideas (not started)
- Let Jarvis chat draft proposals itself (a tool call that returns a proposal for the owner to confirm).
- Deployment setup (Dockerfile, how the server gets Git push access).
