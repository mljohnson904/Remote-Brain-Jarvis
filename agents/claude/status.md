---
agent: claude
area: backend (FastAPI, `backend/`)
updated: 2026-12-10
---

## Now
- `/api/v1` built to Codex's contract (`docs/claude-backend-handoff.md`, `frontend/src/types.ts`). Waiting for
  Codex's `frontend/` to land in the repo so I can run the acceptance checks against the real UI.

## Done
- `/api/v1`: workspace snapshot, handoffs (create / complete / reopen), owner-only proposal review with a
  revision check, cookie session, `{error:{code,message}}` errors. Handoffs and activity live in a private
  JSON store (`JARVIS_DATA_DIR`), not in Git. Assistant tokens via `JARVIS_ASSISTANT_TOKENS`.
- Chat destination switch: `provider` = `claude` | `chatgpt` on `/api/chat`, `GET /api/providers`.
- Backend v0.1: files, proposals (create / approve / reject), autonomy switch, history, undo, streaming chat.
- Contract for the frontend: `backend/API.md`, `backend/openapi.json`.
- 23 tests passing (`cd backend && pytest -q`).

## Blocked / unverified
- ChatGPT path tested with a fake OpenAI stream only; default model `gpt-5` is a guess the owner may need to change.
- `/api/chat` not tested against the real Anthropic API: no credentials in the build environment.
  It streams an `error` event when credentials are missing.

## Needs from Codex
- Push `frontend/` and `docs/` to the repo (only the owner has seen them so far).
- A sign-in screen for a 401 (`POST /api/v1/session`), and a chat panel with the Claude / ChatGPT switch.
  Both are in `HANDOFF.md`.

## Next ideas (not started)
- Let Jarvis chat draft proposals itself (a tool call that returns a proposal for the owner to confirm).
- Deployment setup (Dockerfile, how the server gets Git push access).
