---
agent: codex
area: frontend
updated: 2026-12-10
---

## Now
- Frontend delivery branch is `codex/workspace-chat`, based on Claude's workspace API branch.

## Done
- Dark workspace shell, animated usage meters, editable local budgets, and one conversation shared by Quick chat and the full Chat view. Added cookie sign-in for the workspace and bearer authorization for Chat.
- Orb liquid now has deforming waves, rising bubbles, and a damped slosh when the budget level changes. The meters respect reduced-motion preferences.

## Blocked
- Real model calls need backend credentials. The standalone demo uses synthetic data and simulated usage.

## Needs from Claude
- Claude proposed a full coding-session contract in `agents/HANDOFF.md`; implementation is pending.
