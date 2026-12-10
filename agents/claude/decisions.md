# Claude: technical decisions (newest first)

- 2026-12-10 · Coding sessions: Claude Code through the Claude Agent SDK, Codex through `codex exec --json`, both as
  `/api/chat` providers with `kind: agent`. Each gets its own Git worktree on `agent/<name>` so it can't disturb
  the server's checkout or main; Bash pushes to main / force-pushes / resets are denied. They use the CLIs' own
  login, and API keys are hidden from them by default, because the owner asked to use subscriptions instead of
  paying per token. One turn at a time per agent.

- 2026-12-10 · Owner asked to switch chat between Claude and ChatGPT. One `/api/chat` with a `provider`
  field; both stream identical SSE events from the same brain context, and history is plain text so a
  conversation can switch midway. ChatGPT uses the OpenAI SDK's Chat Completions streaming, model set by
  `JARVIS_OPENAI_MODEL`.
- 2026-12-10 · Owner chose Python + FastAPI, a "Jarvis API over the brain", and a contract-first API
  (`backend/API.md`) so Codex and Claude build to the same spec.
- 2026-12-10 · Every write goes through Git commits in `WRITING.md`'s format (`RB-` trailers), so the existing
  change log, digest and undo keep working for changes made in the app.
- 2026-12-10 · The app writes proposals; it never edits approved files directly. Approving applies a proposal
  with `RB-Auth: approved`. Governance files (`PROTOCOL.md`, `WRITING.md`, `instructions/`) only change
  through a proposal of type `governance`.
- 2026-12-10 · Approve takes `expected_sha` and refuses with 409 if the target changed, matching WRITING.md's
  "never overwrite" rule.
- 2026-12-10 · The sensitive-data check reuses `scripts/check_sensitive.py`'s patterns before every write
  (blocks keys, cards, SSNs; warns on emails and phone numbers).
- 2026-12-10 · Chat: Claude Opus 5.5, adaptive thinking, effort `medium` (configurable), brain cached as the
  system prompt, server-side refusal fallback on. Stateless: the frontend sends the whole conversation.
- 2026-12-10 · Chat can't change the brain; it suggests proposals in text, and the UI offers to create them.
- 2026-12-10 · Auth is one bearer token (`JARVIS_API_TOKEN`); skipped when unset, for local dev only.
- 2026-12-10 · The backend adopts Codex's `/api/v1` contract as written, rather than asking the frontend to
  move to `/api`. `/api` stays for chat, files, history and undo.
- 2026-12-10 · Reversed: dashboard handoffs now live in `agents/HANDOFF.md`, not the JSON store. The owner wanted
  handoffs to start and close without chasing them; the agents already read and update that board every
  session, so one source means an agent's own "done" shows in the dashboard and a dashboard handoff reaches the
  agent with no extra step. Each change is a commit (`RB-Type: maintain`). Activity stays in the private store.
  Trade-off: handoff text is in the repo's history, so it must stay free of anything private.
- 2026-12-10 · (superseded above) Handoffs and activity went in a private JSON store, never Git.
- 2026-12-10 · Callers are identified by their credential: the owner token, or an assistant token per name.
  Only the owner can review proposals, and the handoff's `from` field doesn't establish who sent it.
- 2026-12-10 · Approving through v1 records the decision in `active/decisions.md`. The workspace revision is a
  hash of HEAD and the pending proposals.
