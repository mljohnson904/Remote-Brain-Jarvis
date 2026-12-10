# Jarvis API contract

This is the contract between the Jarvis frontend and backend. The machine-readable version is
[`openapi.json`](openapi.json) (also served live at `GET /openapi.json`, with interactive docs at `/docs`).
If the frontend needs something that isn't here, add it to this file first so both sides agree.

- **Base URL:** `http://localhost:8000` in development (`VITE_API_URL` / `NEXT_PUBLIC_API_URL` on the frontend).
- **Auth:** every route except `/api/health` needs `Authorization: Bearer <JARVIS_API_TOKEN>`. If the server has
  no token set (local dev), auth is skipped. `GET /api/health` returns `auth_required` so the UI knows whether to ask for one.
- **Errors:** JSON. Brain errors look like `{"error": "forbidden" | "notfound" | "conflict" | "brainerror", "message": "..."}`;
  validation errors are FastAPI's `{"detail": ...}`. Status codes: `401` bad token, `403` path not allowed,
  `404` missing, `409` conflict (stale sha, nothing to apply, undo conflict), `422` invalid input or sensitive data, `503` no AI credentials.
- **Every write is a Git commit** in the format `WRITING.md` requires (`RB-` trailers). Responses include `commit` (the sha).

## Concepts the UI should show

| Concept | Meaning |
|---|---|
| Approved files | `memory/`, `active/`, `work/`: facts the owner approved (`approved: true` in file lists) |
| Proposals | `proposals/*.md`: changes waiting for the owner's yes or no. Never facts. |
| Autonomy | `paused` (default) or `on`. Owner-only switch. Show it prominently. |
| History | Commits with their `RB-` trailers; any `RB-Change` id can be undone. |

## Workspace API (`/api/v1`): what the Codex frontend uses

Codex's dashboard (`frontend/`) is built to the contract in `docs/claude-backend-handoff.md` and the types in
`frontend/src/types.ts`. The backend implements it as written. Every successful response is the whole
`Workspace` snapshot: `{revision, projects, handoffs, proposals, memory, activity}`. Dates are ISO 8601 with an
offset, and lists are newest first. Responses carry `Cache-Control: no-store`.

| Method and path | Body | Result |
|---|---|---|
| `GET /api/v1/workspace` | none | `200` with the snapshot |
| `POST /api/v1/handoffs` | `HandoffDraft` | `201` with the snapshot (new open handoff + activity) |
| `PATCH /api/v1/handoffs/{id}` | `{"status": "open" \| "complete"}` | `200`. The same status again adds no activity. |
| `PATCH /api/v1/proposals/{id}` | `{"status": "approved" \| "rejected", "revision": "<snapshot revision>"}` | `200` after the commit lands. **Owner only.** |
| `POST /api/v1/session` | `{"token": "..."}` | `204` and an HttpOnly, SameSite=Strict cookie, so a browser can sign in without storing the token |
| `DELETE /api/v1/session` | none | `204`, signs out |

**Errors** are `{"error": {"code": "...", "message": "..."}}`, and the message is safe to show. The codes are:
- `400` for `invalid_input`, `invalid_direction`, `missing_field`, `too_long` or `unknown_project`;
- `401` for `unauthenticated`;
- `403` for `owner_only` or `cross_site`;
- `404` for `not_found`;
- `409` for `stale_revision`, `not_pending` or `conflict` (for example, a proposal with no proposed content);
- `422` for `sensitive`.

**Who is calling** comes from the credential, never from the body. The owner token is `JARVIS_API_TOKEN`.
Assistant tokens come from `JARVIS_ASSISTANT_TOKENS="codex:<token>,claude:<token>"`. Send the token as a bearer
header, or as the session cookie. A request that uses the cookie and changes something must come from the same
origin. With no token configured (local dev), every caller is the owner. Assistants can read and manage
handoffs. Only the owner can review proposals.

**Where the data comes from:**

| Field | Source |
|---|---|
| `projects` | `active/projects/*.md`, using the frontmatter fields `name`/`title`, `description`, `status` (active, review or planned), `category` (product, engineering or operations), `updated` and `next_action`. Without `next_action`, it uses a `## Next action` section or a "next" line under `## Status`. |
| `memory` | Non-empty files in `memory/**` (`preference`), `active/decisions.md` (`decision`) and `active/projects/*` (`project`). `id` is the path. |
| `proposals` | Pending ones are read from `proposals/*.md`. Reviewed ones come from the server's review log. `author` is `codex` for codex or chatgpt sources and `claude` otherwise. `projectId` comes from the proposal's optional `project:` frontmatter, else the project file it targets, else the newest project. Approving adds an `Approved: <question>` line to `active/decisions.md`. |
| `handoffs` | `agents/HANDOFF.md`, the board the agents already work from. Each `## date · from → to · open\|done · project` entry is one handoff; `done` reads as `complete`. Creating one adds an entry at the top and commits it; changing the status rewrites the heading and commits it (`RB-Type: maintain`, `RB-Model` = the caller). An agent marking an entry done in its own commit shows up as complete with no API call. `id` is a hash of the heading and first line. Entries without a project id get the newest project's. |
| `activity` | A private JSON store at `JARVIS_DATA_DIR` (default `backend/.data/`, git-ignored). |
| `revision` | A hash of `HEAD` and the pending proposals. Approving or rejecting checks it, and returns `409 stale_revision` if anything changed. |

When a proposal is approved, the backend writes its proposed content to the target, adds a line to
`active/decisions.md` and deletes the proposal file, all in one commit with `RB-Auth: approved`. Rejecting it
adds a "Rejected: ..." line instead. Because the proposal file is gone after the commit, a retry gets
`409 not_pending` and can't apply the change twice.

## Endpoints (`/api`, used for chat, files, history and undo)

### `GET /api/health` (no auth)
`{"ok": true, "brain_root_exists": true, "auth_required": true}`

### `GET /api/status`
Dashboard summary.
```json
{"autonomy": "paused", "pending_proposals": 2, "files": 18,
 "overdue_reviews": ["work/team.md"], "last_change": { /* a history entry, or null */ }}
```

### `GET /api/files?folder=memory`
`folder` is optional; one of `memory, active, work, proposals, research, archive, reports, exports, instructions, agents`.
`agents` holds the build agents' own notes (`agents/claude/`, `agents/codex/`, `agents/HANDOFF.md`): read-only through the API, never the owner's facts.
```json
{"files": [{"path": "memory/profile.md", "folder": "memory", "name": "profile",
            "description": "Who the owner is...", "updated": "2026-12-10", "review_by": null,
            "approved": true, "size": 412}]}
```

### `GET /api/files/{path}`
e.g. `/api/files/memory/profile.md`.
```json
{"path": "memory/profile.md", "frontmatter": {"name": "profile", "description": "...", "updated": "..."},
 "body": "markdown without frontmatter", "content": "full file text", "sha": "40-char sha1 of content"}
```

### `GET /api/proposals`
`{"proposals": [Proposal, ...]}` where
```json
{"id": "2026-12-10-jarvis-concise-answers", "path": "proposals/2026-12-10-jarvis-concise-answers.md",
 "type": "add", "target": "memory/preferences.md", "source": "jarvis", "created": "2026-12-10",
 "why_owner": "unsure", "question": "...", "change": "...", "basis": "...",
 "proposed_content": "full new file text, or null", "sha": "..."}
```

### `GET /api/proposals/{id}`
A Proposal plus `current_target` (the same shape as `GET /api/files/{path}`, or `null` if the target is new).
Use it to render a diff between `current_target.content` and `proposed_content`.

### `POST /api/proposals` → `201`
```json
{"type": "add|correct|remove|archive|governance", "target": "memory/preferences.md",
 "question": "What the owner decides", "change": "The exact change", "basis": "What the owner said",
 "why_owner": "interpretation|contradiction|research promotion|major decision|governance|unsure",
 "source": "jarvis", "proposed_content": "optional full new file text", "slug": "optional-short-name"}
```
Returns the Proposal plus `commit` and `warnings` (e.g. an email address spotted). Targets must be under
`memory/ active/ work/ archive/ research/`, or a governance file (`PROTOCOL.md`, `WRITING.md`, `instructions/`)
with `type: "governance"`. Content that looks like a credential, card or SSN is refused with `422`.

### `POST /api/proposals/{id}/approve`
```json
{"content": "optional final text (overrides proposed_content)", "expected_sha": "target sha the owner reviewed",
 "note": "owner's own words, optional", "record_decision": false, "project": "optional"}
```
Writes the target, deletes the proposal, optionally logs it in `active/decisions.md`, commits with `RB-Auth: approved`.
Send `expected_sha` = `current_target.sha` so a target that changed meanwhile gives `409` instead of being overwritten.
`409` also if there is no content to apply. Returns `{"approved": id, "target": path, "commit": sha, "warnings": []}`.

### `POST /api/proposals/{id}/reject`
`{"reason": "optional", "record_decision": true, "project": "optional"}` → `{"rejected": id, "commit": sha}`.
Adds a `Rejected: ...` line to `active/decisions.md` so no assistant suggests it again.

### `PUT /api/autonomy`
`{"state": "on" | "paused"}` → `{"autonomy": "on", "commit": sha | null}`.
Only call this from an explicit owner action (a confirm dialog), never automatically.

### `GET /api/history?limit=50&path=memory/profile.md`
```json
{"commits": [{"sha": "...", "author": "...", "date": "ISO-8601", "subject": "add: ...", "why": "...",
              "trailers": {"RB-Change": "20261210-jarvis-...", "RB-Type": "add", "RB-Auth": "approved"},
              "files": ["memory/preferences.md"]}]}
```

### `POST /api/undo`
`{"change_id": "20261210-jarvis-...", "reason": "optional"}` → `{"undone": id, "commit": sha}`.
Reverts every commit with that `RB-Change`. If a later change touched the same lines: `409`, nothing changed.

### `GET /api/providers`
The chat destinations the app can switch between.
```json
{"default": "claude",
 "providers": [{"id": "claude", "label": "Claude", "kind": "model", "model": "claude-opus-5-5", "configured": true},
               {"id": "chatgpt", "label": "ChatGPT", "kind": "model", "model": "gpt-5", "configured": false},
               {"id": "claude-code", "label": "Claude Code", "kind": "agent", "model": "", "configured": true},
               {"id": "codex", "label": "Codex", "kind": "agent", "model": "", "configured": true}]}
```
`configured` is a best-effort check that the server has credentials for that provider (for agents: that the
SDK or CLI is installed; whether it's logged in shows up as an `error` on the first message). Show unconfigured
ones disabled, with a hint. `kind` is `model` (answers from the brain, can't change anything) or `agent` (a coding
session that reads files, runs commands and edits code). Make the difference visible.

### `POST /api/chat` (server-sent events)
Request:
```json
{"provider": "claude",
 "messages": [{"role": "user", "content": "What did I decide about the launch?"}],
 "files": ["active/projects/launch.md"]}
```
`provider` is `"claude"` or `"chatgpt"` (omit for the server default). Both answer from the same brain and
stream the same events, so the UI code is identical. The switch can happen mid-conversation: send the same
`messages` history with a different `provider` and the other assistant picks up where the first left off.
The response header `X-Jarvis-Provider` and the `done` event's `provider` say who answered; store it on each
assistant message so the UI can label replies. A missing key for the chosen provider gives `503` before streaming.
`messages` is the whole conversation so far (the server keeps no chat state); the last one must be from the user.
`files` adds brain files to the context on top of the core set (protocol, profile, preferences, decisions,
open questions, index).

**Agent providers (`claude-code`, `codex`): coding sessions.** Claude Code runs through the Claude Agent SDK,
Codex through `codex exec`. Each works in its own Git worktree of this repo on branch `agent/claude-code` or
`agent/codex` (never `main`; pushing to main, force-pushing and resetting main are blocked), keeps its own
conversation, and uses the CLI's own login on the server, so a Claude or ChatGPT subscription works with no API
key. Differences from the model providers:
- send `session` (the id from the previous reply's `session` event) to continue; omit it to start a new session.
  Only the last user message is used; `messages` before it are ignored, as the agent has its own history.
  Keep one `session` per agent provider; a switch to a model provider and back can resume the agent's session;
- no `context` event. The stream starts with `event: session data: {"id": "...", "provider": "codex",
  "branch": "agent/codex"}`, then `text` and `tool` events in any order, then `done` (which also carries
  `session` and `branch`). `tool` is `{"name": "Bash", "summary": "pytest -q"}`: show it as a compact activity
  line, not as reply text;
- one turn at a time per agent: a second request while one runs gets `error` with code `busy`. Other codes:
  `agent_unavailable` (CLI missing, not logged in, worktree failed) and `agent_error`;
- a turn can take minutes. Keep the Stop button: aborting the request stops streaming (the agent may finish its
  current step).

Response is `text/event-stream`. Events, in order:
```
event: context   data: {"files": ["PROTOCOL.md", "memory/profile.md", ...]}
event: text      data: {"text": "partial answer chunk"}        (repeated)
event: done      data: {"provider": "claude", "stop_reason": "end_turn", "model": "...", "usage": {...}}
```
or, at any point, `event: error  data: {"message": "...", "code": "auth|rate_limit|api|connection|internal"}`,
which ends the stream (agent providers add the codes `busy`, `agent_unavailable` and `agent_error`). Because this is a POST, use `fetch` and read `response.body`, not `EventSource`:

```ts
const res = await fetch(`${API}/api/chat`, {
  method: "POST",
  headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
  body: JSON.stringify({ messages }),
});
const reader = res.body!.pipeThrough(new TextDecoderStream()).getReader();
let buf = "";
for (;;) {
  const { value, done } = await reader.read();
  if (done) break;
  buf += value;
  let i;
  while ((i = buf.indexOf("\n\n")) >= 0) {
    const raw = buf.slice(0, i); buf = buf.slice(i + 2);
    const event = raw.match(/^event: (.*)$/m)?.[1];
    const data = JSON.parse(raw.match(/^data: (.*)$/m)?.[1] ?? "{}");
    if (event === "text") onText(data.text);
    else if (event === "error") onError(data.message);
    else if (event === "done") onDone(data);
  }
}
```

Jarvis can't change the brain from chat. When it suggests a durable change, the UI can offer a
"Create proposal" button that posts to `POST /api/proposals`.
