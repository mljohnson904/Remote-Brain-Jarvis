# Jarvis backend

A FastAPI server over this Remote Brain repository. It lets the Jarvis frontend browse memory, create and
decide proposals, flip the autonomy switch, view and undo history, and chat with Claude using the brain as
context. Every write is a Git commit in `WRITING.md`'s format, and the rules in `PROTOCOL.md` are enforced
where code can enforce them (proposal-only targets, governance files need a governance proposal, the
sensitive-data check runs before every write, stale writes are refused).

The contract the frontend codes against is in [`API.md`](API.md) and [`openapi.json`](openapi.json).

## Run it

```bash
cd backend
```

```bash
pip install -r requirements-dev.txt
```

```bash
cp .env.example .env
```

```bash
uvicorn jarvis.main:app --reload --port 8000
```

Then open http://localhost:8000/docs.

**With Codex's dashboard (`frontend/`):** the dashboard calls `/api/v1/...` on its own origin, and in
development Vite proxies those calls. Start the backend on port 8080:

```bash
uvicorn jarvis.main:app --reload --port 8080
```

Then, in `frontend/`, start the dashboard in API mode:

```bash
VITE_DATA_MODE=api REMOTE_BRAIN_API_ORIGIN=http://localhost:8080 npm run dev
```

Leave `JARVIS_API_TOKEN` empty for local development. With a token set, sign the browser in with
`POST /api/v1/session` (it sets a cookie), or have the hosting proxy add the `Authorization` header. The
dashboard needs at least one project file in `active/projects/` before it can create a handoff.

**Chat credentials:** run `ant auth login` on the machine (or set `ANTHROPIC_API_KEY` in the environment).
Everything except `/api/chat` works without them. Chat uses Claude Opus 5.5 with adaptive thinking, the
brain cached as the system prompt, and the API's server-side refusal fallback turned on.

**Switching between Claude and ChatGPT:** chat goes to whichever provider the app asks for (`provider` on
`POST /api/chat`; `GET /api/providers` lists them). ChatGPT needs `OPENAI_API_KEY` in the server's environment,
and `JARVIS_OPENAI_MODEL` picks the model (default `gpt-5`; set it to any chat model your OpenAI account has).
Both answer from the same brain, and a conversation can switch between them midway.

**Git:** the server commits into `JARVIS_BRAIN_ROOT` (this repo by default) as the Git user configured there.
Set `JARVIS_GIT_SYNC=true` on a deployed server to pull before and push after every write (it needs push
access to the repo; a rejected push is rebased and retried, never forced).

**Security:** set `JARVIS_API_TOKEN` to a long random value before exposing the server anywhere, and limit
`JARVIS_CORS_ORIGINS` to the frontend's origin. Anyone holding the token can approve changes to your memory.

## Test

```bash
cd backend && pytest -q
```

Tests run against a throwaway Git copy of the brain; they never touch your real files.

## Layout

| File | What it does |
|---|---|
| `jarvis/main.py` | Routes, auth, request models |
| `jarvis/brain.py` | Reading files and frontmatter, proposals, autonomy, path rules, sensitive check |
| `jarvis/gitops.py` | Commits with `RB-` trailers, history, undo by `RB-Change` id |
| `jarvis/chat.py` | Builds the brain context and streams Claude's answer as server-sent events |
| `jarvis/config.py` | Settings from `JARVIS_*` environment variables or `backend/.env` |
