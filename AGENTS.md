# Instructions for coding agents (Codex and others)

This repo is the owner's Remote Brain (a governed AI memory) plus the Jarvis app built on it.

- **Shared agent memory lives in `agents/`.** Read `agents/README.md` for the rules. At the start of every
  session read `agents/HANDOFF.md`, the other agents' `status.md`, and your own folder. Before you stop,
  update your own folder. Write only in your own folder (Codex: `agents/codex/`) and in `agents/HANDOFF.md`.
- **Codex owns the frontend; Claude owns the backend (`backend/`).** Don't edit the other's code; ask in
  `agents/HANDOFF.md`.
- **The API contract is `backend/API.md`** (and `backend/openapi.json`). Build to it. Propose changes in
  `agents/HANDOFF.md` first.
- **The owner's memory has its own rules.** `memory/`, `active/`, `work/`, `proposals/` and the governance files
  follow `PROTOCOL.md` and `WRITING.md`. Don't edit them while building the app.
- Never commit credentials or `.env` files.
