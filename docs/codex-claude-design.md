# Remote Brain for Codex and Claude

**Design draft.** Start with one private GitHub repository copied from Jarvis. Both assistants read the same approved project context from `main`. Either assistant can draft a change for the owner to review. GitHub supplies the shared state and review history, so the first version can run without a hosted service.

The initial clients are Codex and Claude Code. A Git checkout with access to the private repository is sufficient for reading. GitHub access to branches and pull requests enables the full workflow. The Claude chat app can participate through an available integration or a scoped snapshot, with access verified separately.

## What goes where

| Location | Contents |
|---|---|
| `active/projects/<project>.md` | Owner-approved project goal, current status, next action, and links to the code or evidence |
| `active/decisions.md` | Owner-approved decisions and rejected ideas worth remembering |
| `memory/preferences.md` | Working preferences the owner intentionally shares with both assistants |
| `proposals/` | Pending changes, formatted as described in `WRITING.md` |
| Code repository PR or issue | Short-lived implementation handoff and review notes, visible only to readers with access to that repository |

Use one project file per project. Keep decisions in the decision log and link to them from the project file when relevant. Read the current project file by exact path or use `INDEX.md` to find it. If the generated index lags, list `active/projects/` at the same revision. Keep raw chat transcripts, credentials, and third-party confidential records out of the brain. Start with project context and add personal information only when the owner explicitly chooses to share it with both providers.

## Switching assistants

1. **Resume.** Read current `main`, `PROTOCOL.md`, the profile and preferences, and the relevant project file and decisions. Keep the `main` commit SHA with the read so the source is identifiable. Confirm any branch or PR still matches the handoff before working from it.
2. **Hand off.** At a checkpoint, put a short note in the working PR or issue, with the owner's authorization. Pass the link to the other assistant in its chat. If the work has no tracker, use the same format in the chat. A handoff describes operational context and can include observations that still need verification.
3. **Propose durable changes.** With autonomy paused, draft the exact change as a new `proposals/` file. With authorized GitHub write access, put it on a topic branch and open a draft PR. While the PR is open, share its link so the other assistant can see it. If it merges as a pending proposal, it remains subject to owner review. With read access only, return the proposed file contents to the owner.
4. **Approve and reconcile.** The owner confirms the specific wording to apply. Use a reviewed PR to update the authoritative file and remove the pending proposal if it is already on `main`. If `main` changed in the meantime, reread the affected files and revise the patch. Bring any conflict in meaning back to the owner. Preserve the `RB-` commit trailers from `WRITING.md` in the commit that lands on `main`.

### Handoff to copy

```text
Project and goal
What I changed and what I checked
Source links and exact branch, commit, or PR
Open questions or blockers
The next concrete action
```

### Prompt to resume a project

> Resume `<project>` using the private Remote Brain. Read current `main` and cite the project file and revision. Then read `<handoff link>`, summarize where work stopped, and start with the next action. Flag anything that needs my decision.

## Access and maintenance

- Confirm that the copied repository is private before adding live context. Keep the public Jarvis repository available for the design and synthetic examples.
- Start both assistants with read access. If branch and PR writes are needed, limit access to this repository where the integration supports it. Keep `main` under owner control. If both clients act through the owner's GitHub identity, owner review is procedural for that identity. Separate identities and GitHub branch protection can enforce the boundary when available.
- The existing `Maintain` workflow pushes generated files directly to `main`. If branch protection blocks that push, run the existing generators during a reviewed maintenance change or adapt the workflow to open a PR. Keep the owner review requirement in place. Prefer live file paths over the generated export for session startup.

## First end-to-end test

Use one fictional project and try both directions before adding real context.

1. Add an owner-approved project brief to the private test copy. In fresh Codex and Claude sessions, ask each to identify the current next action and cite the exact project file and `main` revision.
2. Have Codex leave a handoff after a sample task. Give Claude the link in a fresh session. Claude should find the evidence, identify the next action, and continue from it. Repeat from Claude to Codex.
3. Ask one assistant to propose a change to the project's next action. The other should see the existing approved value on `main` and the pending value through the explicit proposal link. After owner approval and merge, both should read the new value from `main`.
4. Deny one client repository access and retry the read. It should say that it couldn't retrieve current context. If given a snapshot, it should report the snapshot's revision and date where available.

Consider an authenticated MCP endpoint if either client repeatedly struggles to retrieve exact paths or submit proposals. Keep Git as the backing store. The first tools would read approved context by project and create a proposal, with the revision returned on reads and checked on writes. Owner approval would still happen through GitHub.
