# Remote Brain frontend

The Jarvis workspace brings projects, handoffs, proposals, memory, and assistant chat into one interface. Quick chat on Overview and the full Chat view share one conversation and provider selection. Demo mode uses sample records and saves workspace changes in the current browser.

## Run locally

Use Node.js 22.12 or newer.

```sh
npm ci
npm run dev
```

Run `npm run build` for a TypeScript check and a production build in `dist/`. The default build is a demo. The demo uses no credentials or real workspace data.

## Connect Jarvis

The frontend uses the [backend API](../backend/API.md). Start the backend on your chosen port, then point Vite's API proxy at it:

```sh
VITE_DATA_MODE=api VITE_CHAT_MODE=api REMOTE_BRAIN_API_ORIGIN=http://localhost:8080 npm run dev
```

The workspace signs in with an HttpOnly session cookie. Chat uses a bearer token when the backend requires one and keeps that token and the conversation in tab memory. Provider API keys belong on the backend. The two mode flags are independent. For a direct chat connection, set `VITE_API_URL` and allow the frontend origin in `JARVIS_CORS_ORIGINS`.

The provider selector reflects the integrations enabled by the backend. The current backend supports Claude and ChatGPT model APIs. Codex and Claude Code coding sessions need their own backend integrations.

Build with `VITE_DATA_MODE=api VITE_CHAT_MODE=api npm run build` and serve the build on the same origin as the backend's `/api/` routes. Handoff links require workspace access.

## Usage meters

Each orb tracks input and output tokens reported in completed chat replies in the current tab. Demo mode starts with simulated Codex and Claude Code usage and adds 4,000 simulated tokens for each demo message. **Edit budgets** sets the local reference amount per assistant in this browser. These budgets are display targets. Provider quotas and limits are managed by the provider.
