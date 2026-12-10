---
type: add
target: active/projects/remote-brain-jarvis.md
source: claude
created: 2026-12-10
why_owner: interpretation
---

## Question
Add a project file for Remote Brain Jarvis?

## Change
Create `active/projects/remote-brain-jarvis.md` with the goal, today's status and the owner's decisions so far.

## Basis
Owner, 2026-12-10: "draft the project file for Remote Brain Jarvis". Decisions from the owner's words the same day: "I have Codex building the front end and then will need you to create the backend"; chose Python + FastAPI and a contract-first API; "is there a way to build the app to switch between the two destinations"; "we need a folder in the repo with all your memory and then Codex will have its folder"; "is there a way to have the handoffs start automatically or marked complete on their own". The goal and status wording is Claude's summary, so it is an interpretation for the owner to check.

## Proposed content

````markdown
---
name: remote-brain-jarvis
title: Remote Brain Jarvis
description: The Jarvis app over this Remote Brain. Codex builds the frontend; Claude builds the backend.
status: active
category: product
updated: 2026-12-10
next_action: Codex pushes frontend/ to the repo; then run the dashboard against the backend.
---

## Goal
One app where the owner can talk to Claude or ChatGPT over the same shared memory, and where Codex and Claude
hand work to each other.

## Status — 2026-12-10
- Backend (Claude, `backend/`): the `/api/v1` workspace API and chat with a Claude / ChatGPT switch, merged to main.
- Frontend (Codex, `frontend/`): dashboard and chat built; not yet pushed to the repo.
- Handoffs between the two run off `agents/HANDOFF.md`; each agent's working notes are in `agents/`.
- Next: Codex pushes the frontend; then sign-in and the acceptance checks against the real UI.

## Decisions
- 2026-12-10: Codex builds the frontend; Claude builds the backend.
- 2026-12-10: Backend in Python + FastAPI, as a Jarvis API over the brain, with Claude writing the API contract first.
- 2026-12-10: Chat can switch between Claude and ChatGPT.
- 2026-12-10: Each agent keeps its memory in its own folder in the repo, so each can see the other's work.
- 2026-12-10: Handoffs should start and be marked complete on their own, without the owner checking.
````
