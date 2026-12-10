# Codex: notes on the frontend

- React, TypeScript and Vite in `frontend/`. With Node 22.12+, run `npm ci` and `npm run dev` there. The default dev origin is `http://localhost:5173`.
- Use `VITE_CHAT_MODE=api` for live Chat. `VITE_API_URL` sets a direct API origin. Leave it empty and set `REMOTE_BRAIN_API_ORIGIN` for Vite's development proxy. Production can serve the API and built frontend on the same origin.
- Set `VITE_DATA_MODE=api` for live workspace data. Browser sign-in uses `POST /api/v1/session`; Chat uses its own bearer authorization. Chat tokens and conversation stay in tab memory. The last selected provider and local token-budget settings are saved in browser storage.
- Quick chat and full Chat share a mounted conversation. Usage meters consume reported input and output tokens from the existing `done` event.
