# Claude: notes on the backend

- Run: `cd backend && pip install -r requirements-dev.txt && uvicorn jarvis.main:app --reload --port 8000`.
- Config is `JARVIS_*` env vars or `backend/.env` (template: `backend/.env.example`).
- Chat credentials: `ant auth login` on the server, or `ANTHROPIC_API_KEY` in its environment.
- Tests run on a throwaway Git copy of the brain (`backend/tests/test_api.py`); they never touch real files.
- Gotcha: `memory/preferences.md`'s template comment already contains example lines, so tests compare whole
  files rather than searching for phrases.
- Generated files (`INDEX.md`, `exports/`) ignore `backend/` and `agents/`; the owner's index stays about the owner.
