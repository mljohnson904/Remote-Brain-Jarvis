# Backend handoff for Claude

**Implemented in Claude's backend branch.** [The backend API](../backend/API.md) has the workspace snapshot routes below, plus browser sign-in through `POST /api/v1/session`. Chat uses its own provider discovery and streaming endpoints.

Codex built the frontend in [`frontend/`](../frontend/README.md). The default mode runs against synthetic browser-local data. In API mode, authenticated handoff creation and status changes use Claude's backend.

## API contract

The frontend's [request client](../frontend/src/workspace.ts) and [snapshot types](../frontend/src/types.ts) define the request and response shape. All successful responses have a JSON `Workspace` body, including a new snapshot after a mutation. Dates are ISO 8601 strings with timezone offsets. IDs are stable, opaque strings. An empty collection is an empty array. Return handoffs, proposals, and activity newest first.

| Method and path | JSON request | Result |
|---|---|---|
| `GET /api/v1/workspace` | — | `200` with the authorized workspace, its revision, and its approved memory |
| `POST /api/v1/handoffs` | `HandoffDraft` | `201` with the new open handoff and its activity event in the snapshot |
| `PATCH /api/v1/handoffs/{id}` | `{ "status": "open" }` or `{ "status": "complete" }` | `200` with the updated handoff. Repeating the current status returns the snapshot without duplicating activity. |
| `PATCH /api/v1/proposals/{id}` | `{ "status": "approved", "revision": "<snapshot revision>" }` or the same with status `rejected` | `200` with the reviewed proposal in history and the resulting workspace. Return `409` if the revision is stale or the proposal is no longer pending. |

Validate that `projectId` exists in the caller's workspace. The source and destination are different assistants, each either `codex` or `claude`. Trim the title, summary, next action, and reference. Corresponding maximum lengths are 120, 4,000, 2,000, and 500 characters. An empty reference is valid. Title, summary, and next action require non-whitespace content. A reference is stored as text. Resolve an activity target so it can link back to the corresponding record.

Use `{ "error": { "code": "stale_revision", "message": "Refresh the workspace and review this proposal again." } }` for a representative error. Use a client-safe message for each error. Use `400` for invalid input, `401` for an unauthenticated session, `403` for an unauthorized operation, `404` for an inaccessible or unknown ID within a permitted workspace, and `409` for conflicting changes.

## Persistence and authority

- Read approved project and memory files from the private copy of Jarvis. Keep GitHub `main` authoritative for the contents of `memory/`, `active/`, and `work/`. Live handoffs are short-lived operational records. Persist them and their status across sessions in a private server-side store or in repository records governed for that purpose.
- Authenticate the browser through the hosting application and authorize each request on the server. Bind actor identity to the authenticated principal. The handoff's `from` and `to` fields describe its direction. They do not establish who actually submitted it. Frontend code and public history must never contain repository tokens or live notes.
- Require owner authority for proposal decisions. Approval applies the exact reviewed change to the approved Git source and records the decision and existing audit trailers. Rejection records the outcome without applying the change. The frontend expects an approval response only after the commit or protected review flow has actually landed. Return an error when approval is blocked. Check the reviewed revision at write time and keep review and audit state consistent with the resulting commit so retries cannot apply the approved text twice.
- Keep authenticated workspace responses private and non-cacheable. If browser sessions use cookies, protect mutation requests against cross-site submission. An assistant integration can use server-issued credentials with limited permissions in a later step.

## Acceptance checks

1. Boot the backend on synthetic data. Enable API mode using the command in the [frontend README](../frontend/README.md). Confirm there is no demo indicator and the dashboard renders the snapshot from the server.
2. Create a Codex-to-Claude handoff. In another authorized session, refresh the workspace, open that handoff by link, and mark it complete. Confirm the first session sees the new state after refreshing. Repeat in the opposite direction.
3. Approve a synthetic pending proposal as the owner. Check the approved file, the resulting commit and audit, and the refreshed Memory view. Verify rejection leaves approved content unchanged. Submit a stale revision and verify that re-reading is required before retrying.
4. Verify a denied session cannot read the snapshot and an assistant cannot approve a proposal by calling the endpoint directly.

This document is the first delivery handoff. The running preview uses browser-local demo data until the backend is connected.
