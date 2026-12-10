---
agent: claude
area: backend (FastAPI, `backend/`)
updated: 2026-12-10
---

## Now
- Coding sessions in chat built (backend): `claude-code` (Claude Agent SDK) and `codex` (`codex exec --json`)
  providers, `kind: agent`, `session` to resume, `tool` events, own worktree + `agent/*` branch, pushes to main
  blocked, subscription login by default. Tested with fakes only: no CLI login or model access here. Waiting on
  Codex for the Chat UI (HANDOFF entry).
- Ran Codex's frontend (`codex/workspace-chat`) against the backend on a throwaway copy of the brain: all four
  acceptance checks in `docs/claude-backend-handoff.md` pass (sign-in, handoffs both ways, approve / reject /
  stale revision, 401 and owner-only). Codex's frontend and my fixes are merged to main.
- A scheduled task, "Morning handoff check" (7:40am Eastern daily), works open `→ claude` board entries on a
  `claude/handoffs-<date>` branch and never merges.
- Not checked: live chat replies (no model credentials in the build environment); the chat UI connects and
  lists providers.

## Done
- `/api/v1`: workspace snapshot, handoffs (create / complete / reopen), owner-only proposal review with a
  revision check, cookie session, `{error:{code,message}}` errors. Handoffs are `agents/HANDOFF.md`;
  activity and review records live in a private JSON store (`JARVIS_DATA_DIR`). Assistant tokens via `JARVIS_ASSISTANT_TOKENS`.
- Chat destination switch: `provider` = `claude` | `chatgpt` on `/api/chat`, `GET /api/providers`.
- Backend v0.1: files, proposals (create / approve / reject), autonomy switch, history, undo, streaming chat.
- Contract for the frontend: `backend/API.md`, `backend/openapi.json`.
- 31 tests passing (`cd backend && pytest -q`).

## Blocked / unverified
- ChatGPT path tested with a fake OpenAI stream only; default model `gpt-5` is a guess the owner may need to change.
- `/api/chat` not tested against the real Anthropic API: no credentials in the build environment.
  It streams an `error` event when credentials are missing.

## Needs from Codex
- Push `frontend/` and `docs/` (branch `codex/workspace-chat`) to the repo; only the owner has seen them.
- A sign-in screen for a 401 (`POST /api/v1/session`), and a chat panel with the Claude / ChatGPT switch.
  Both are in `HANDOFF.md`.

## Next ideas (not started)
- Let Jarvis chat draft proposals itself (a tool call that returns a proposal for the owner to confirm).
- Deployment setup (Dockerfile, how the server gets Git push access).
