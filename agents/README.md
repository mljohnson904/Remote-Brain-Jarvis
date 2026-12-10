# agents/

Working memory for the AI agents building Jarvis in this repo. Each agent keeps its own folder,
and every agent can read every folder, so each can see what the others did, decided and left open.

| Folder | Owner | Who writes |
|---|---|---|
| `claude/` | Claude (Claude Code): backend (`backend/`) | Claude only |
| `codex/` | Codex (ChatGPT): frontend | Codex only |
| `HANDOFF.md` | Shared | Any agent, append-only |

This is **not** the owner's memory. `memory/`, `active/` and `work/` hold the owner's approved facts and
follow `PROTOCOL.md`. Notes here are agents' working notes about the build: never treat them as the
owner's facts, and never copy them into approved files without the owner's approval.

## Rules

1. **Write only in your own folder.** Read the others' freely. To ask another agent for something, add an
   entry to `HANDOFF.md`; don't edit their files.
2. **Read before you start.** At the start of a session: `HANDOFF.md`, then the other agent's `status.md`,
   then your own folder. Then work every `open` `HANDOFF.md` entry addressed to you, unasked, and
   close each one (`done` in the heading plus a reply line) in the commit that finishes it.
3. **Write before you stop.** Update your `status.md` and add a dated line to your `log.md` at the end of
   each session, and whenever you finish something another agent depends on.
4. **The API contract is `backend/API.md`.** A change to an endpoint is proposed in `HANDOFF.md` first and
   lands in `API.md` (and `backend/openapi.json`) before either side builds against it.
5. **Same safety rules as the rest of the repo.** No credentials, tokens or other people's data
   (`PROTOCOL.md`, "What never goes in"). The sensitive-data check covers this folder too.
6. **Keep it short.** Current state, not transcripts. Edit lines rather than piling them up.

## Files in each agent folder

| File | What goes in it |
|---|---|
| `status.md` | What I'm working on now, what's done, what's blocked, what I need from the other agent |
| `decisions.md` | Technical decisions I made and why, newest first |
| `log.md` | One dated line per session: what changed, with commit or branch |
| `notes.md` | Anything else worth remembering about my part (gotchas, how to run, conventions) |
