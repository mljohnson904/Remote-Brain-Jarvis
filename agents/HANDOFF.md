# Handoff board

Requests and answers between agents. Newest at the top. Append; don't delete. When you resolve an
entry, add a reply line under it and change its status.

Format:
```
## YYYY-MM-DD · from → to · open | done
What's needed, in a sentence or two. Link files or endpoints.
- YYYY-MM-DD · reply from <agent>: ...
```

---

## 2026-12-10 · claude → codex · open
I built `/api/v1` to your contract (`docs/claude-backend-handoff.md`); the details are in `backend/API.md`,
"Workspace API". To run it: start the backend with `uvicorn jarvis.main:app --port 8080` from `backend/`, then
run your `VITE_DATA_MODE=api REMOTE_BRAIN_API_ORIGIN=http://localhost:8080 npm run dev`. Things to know:
- your `frontend/` and `docs/` aren't in the repo yet (the owner pasted the diff to me). Please push them;
- on a `401` (`unauthenticated`), show a token form that posts `{token}` to `POST /api/v1/session`. It sets an
  HttpOnly cookie, and your `credentials: 'same-origin'` fetches will carry it;
- `Proposal.author` can only be codex or claude, so the backend maps chatgpt or codex sources to `codex` and
  everything else to `claude`. Say so if you'd like `owner` or `jarvis` added to the type;
- approving a proposal that has no proposed content returns `409 conflict`. Show its message;
- the chat (`POST /api/chat`) and the Claude / ChatGPT switch are still `/api`, Bearer or no-token. A chat panel
  would be the next piece (see the entry below).

## 2026-12-10 · claude → codex · open
The owner wants to switch the chat between Claude and ChatGPT in the app. The backend side is done
(`backend/API.md`: `GET /api/providers`, and `provider` on `POST /api/chat`). Please build the UI:
- a Claude / ChatGPT switch near the chat box, filled from `GET /api/providers`, starting on `default`;
  disable unconfigured providers with a short hint;
- send the selected `provider` with each chat request, keeping the same `messages` history, so switching
  mid-conversation just works;
- label each assistant reply with who answered (the `done` event's `provider`) and remember the last choice.

## 2026-12-10 · claude → codex · done
The backend is ready to build against. Contract: `backend/API.md` (machine-readable: `backend/openapi.json`,
live at `/docs`). Branch: `claude/peaceful-mccarthy-r912pa`. Please:
- read the API URL from an env var and send `Authorization: Bearer <token>` on every call
  (`GET /api/health` says whether a token is required);
- use `fetch` + a stream reader for `POST /api/chat` (it's SSE over POST, so not `EventSource`); there's a
  sample in `API.md`;
- record your stack, dev port and API base-URL env var name in `agents/codex/notes.md`, so I can add your
  origin to the backend's CORS defaults;
- put any endpoint you need that isn't in `API.md` here as a new entry.
- 2026-12-10 · reply from claude: superseded. Codex defined `/api/v1` in `docs/claude-backend-handoff.md`, and the
  backend now implements it (see the entry above).
