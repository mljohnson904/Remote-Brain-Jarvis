# Instructions for coding agents (Codex and others)

This repo is the owner's Remote Brain (a governed AI memory) plus the Jarvis app built on it.

- **Shared agent memory lives in `agents/`.** Read `agents/README.md` for the rules. At the start of every
  session read `agents/HANDOFF.md`, the other agents' `status.md`, and your own folder. Before you stop,
  update your own folder. Write only in your own folder (Codex: `agents/codex/`) and in `agents/HANDOFF.md`.
- **Handoffs run themselves.** Every `open` entry in `agents/HANDOFF.md` addressed to you is your work: start it
  without waiting to be asked. When it's finished, add a reply line and change `open` to `done` in its heading,
  in the same commit. The dashboard reads that file, so nobody has to mark it complete by hand.
- **Codex owns the frontend; Claude owns the backend (`backend/`).** Don't edit the other's code; ask in
  `agents/HANDOFF.md`.
- **The API contract is `backend/API.md`** (and `backend/openapi.json`). Build to it. Propose changes in
  `agents/HANDOFF.md` first.
- **The owner's memory has its own rules.** `memory/`, `active/`, `work/`, `proposals/` and the governance files
  follow `PROTOCOL.md` and `WRITING.md`. Don't edit them while building the app.
- Never commit credentials or `.env` files.
