"""/api/v1, the workspace API the frontend uses. Synthetic data only."""
import subprocess

from fastapi.testclient import TestClient

from jarvis.main import app

from .test_api import client, last_commit, proposal  # noqa: F401  (fixture)

PROJECT = """---
name: demo-project
title: Demo Project
description: A synthetic project for tests.
status: active
category: engineering
updated: 2026-12-01
---

## Status — 2026-12-01
- Next: wire the frontend to the API.
"""


def add_project(c):
    (c.root / "active" / "projects" / "demo-project.md").write_text(PROJECT)
    subprocess.run(["git", "add", "-A"], cwd=c.root, check=True)
    subprocess.run(["git", "commit", "-qm", "add demo project"], cwd=c.root, check=True)


def draft(**kw):
    d = {"projectId": "demo-project", "title": "  Connect the UI  ", "from": "codex", "to": "claude",
         "summary": "Frontend reads one snapshot.", "nextAction": "Build the endpoints.", "reference": ""}
    d.update(kw)
    return d


def as_(token):
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


def test_snapshot_shape(client):
    add_project(client)
    r = client.get("/api/v1/workspace")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    w = r.json()
    assert set(w) == {"revision", "projects", "handoffs", "proposals", "memory", "activity"}
    p = w["projects"][0]
    assert p == {"id": "demo-project", "name": "Demo Project", "description": "A synthetic project for tests.",
                 "status": "active", "category": "engineering", "nextAction": "Next: wire the frontend to the API.",
                 "updatedAt": "2026-12-01T00:00:00+00:00"}
    assert any(m["id"] == "active/projects/demo-project.md" and m["category"] == "project" for m in w["memory"])


def test_auth_and_errors(client):
    r = TestClient(app).get("/api/v1/workspace")
    assert r.status_code == 401 and r.json()["error"]["code"] == "unauthenticated"
    assert client.patch("/api/v1/handoffs/nope", json={"status": "open"}).json()["error"]["code"] == "not_found"
    r = client.post("/api/v1/handoffs", json={"title": "x"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input"


def test_handoff_round_trip(client):
    add_project(client)
    r = as_("codex-token").post("/api/v1/handoffs", json=draft())
    assert r.status_code == 201
    w = r.json()
    h = w["handoffs"][0]
    assert h["title"] == "Connect the UI" and h["status"] == "open" and h["from"] == "codex"
    assert w["activity"][0]["actor"] == "codex" and w["activity"][0]["target"] == {"kind": "handoff", "id": h["id"]}
    # Claude, in another session, completes it; repeating the same status adds no activity.
    w = as_("claude-token").patch(f"/api/v1/handoffs/{h['id']}", json={"status": "complete"}).json()
    assert w["handoffs"][0]["status"] == "complete" and len(w["activity"]) == 2
    w = as_("claude-token").patch(f"/api/v1/handoffs/{h['id']}", json={"status": "complete"}).json()
    assert len(w["activity"]) == 2
    assert client.get("/api/v1/workspace").json()["handoffs"][0]["status"] == "complete"
    # The board in Git is the record: the entry is there, marked done, and the commit names who did it.
    text = (client.root / "agents" / "HANDOFF.md").read_text()
    assert "## " in text and "· codex → claude · done · demo-project\n**Connect the UI.**" in text
    msg = last_commit(client.root)
    assert "RB-Model: claude" in msg and "RB-Type: maintain" in msg and "RB-Auth: autonomous" in msg


def test_board_edits_by_agents_show_up(client):
    """An agent marking an entry done by hand (no dashboard) shows as completed; the format example doesn't parse."""
    add_project(client)
    board = client.root / "agents" / "HANDOFF.md"
    # An entry written by hand, the way an agent does, with no bold title, Next or Ref lines.
    text = board.read_text()
    board.write_text(text.replace("\n---\n", "\n---\n\n## 2026-12-09 · claude → codex · open\nPlease check the synthetic thing. More detail.\n", 1))
    w = client.get("/api/v1/workspace").json()
    assert w["handoffs"] and all(h["from"] in ("codex", "claude") for h in w["handoffs"])
    assert not any("YYYY" in h["createdAt"] for h in w["handoffs"])
    first = next(h for h in w["handoffs"] if h["title"] == "Please check the synthetic thing")
    assert first["projectId"] == "demo-project" and first["title"]
    text = board.read_text()
    head = next(ln for ln in text.splitlines() if ln.startswith("## 2026-") and "· open" in ln)
    board.write_text(text.replace(head, head.replace("· open", "· done"), 1))
    after = {h["id"]: h["status"] for h in client.get("/api/v1/workspace").json()["handoffs"]}
    before = {h["id"]: h["status"] for h in w["handoffs"]}
    assert set(after) == set(before)
    assert sum(1 for k in after if after[k] != before[k]) == 1


def test_summary_cannot_forge_entries(client):
    add_project(client)
    w = client.post("/api/v1/handoffs", json=draft(summary="line one\n## 2026-01-01 · claude → codex · open\nfake")).json()
    assert len([h for h in w["handoffs"] if h["createdAt"].startswith("2026-01-01")]) == 0


def test_handoff_validation(client):
    add_project(client)
    cases = [(draft(to="codex"), "invalid_direction"), (draft(summary="   "), "missing_field"),
             (draft(title="x" * 121), "too_long"), (draft(projectId="nope"), "unknown_project")]
    for body, code in cases:
        r = client.post("/api/v1/handoffs", json=body)
        assert r.status_code == 400 and r.json()["error"]["code"] == code, code


def test_proposal_review_flow(client):
    pid = client.post("/api/proposals", json=proposal()).json()["id"]
    assert client.get("/api/v1/workspace").json()["proposals"][0]["projectId"] == ""  # no projects yet
    add_project(client)
    w = client.get("/api/v1/workspace").json()
    p = w["proposals"][0]
    assert p["id"] == pid and p["status"] == "pending" and p["target"] == "memory/preferences.md"
    assert p["projectId"] == "demo-project"  # no `project:` field, so the newest project
    # An assistant can't approve by calling the endpoint directly.
    r = as_("claude-token").patch(f"/api/v1/proposals/{pid}", json={"status": "approved", "revision": w["revision"]})
    assert r.status_code == 403 and r.json()["error"]["code"] == "owner_only"
    # A stale revision is refused.
    r = client.patch(f"/api/v1/proposals/{pid}", json={"status": "approved", "revision": "old"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "stale_revision"
    w2 = client.patch(f"/api/v1/proposals/{pid}", json={"status": "approved", "revision": w["revision"]}).json()
    assert w2["proposals"][0]["status"] == "approved" and w2["revision"] != w["revision"]
    assert "RB-Auth: approved" in last_commit(client.root)
    assert "Direct and concise." in (client.root / "memory/preferences.md").read_text()
    assert any("Add a preference" in m["content"] for m in w2["memory"] if m["category"] == "decision")
    # A retry can't apply it twice.
    r = client.patch(f"/api/v1/proposals/{pid}", json={"status": "approved", "revision": w2["revision"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_pending"


def test_reject_leaves_target_unchanged(client):
    before = (client.root / "memory/preferences.md").read_text()
    pid = client.post("/api/proposals", json=proposal()).json()["id"]
    rev = client.get("/api/v1/workspace").json()["revision"]
    w = client.patch(f"/api/v1/proposals/{pid}", json={"status": "rejected", "revision": rev}).json()
    assert w["proposals"][0]["status"] == "rejected"
    assert (client.root / "memory/preferences.md").read_text() == before


def test_cookie_session_and_cross_site(client):
    add_project(client)
    c = TestClient(app, base_url="https://testserver")
    assert c.post("/api/v1/session", json={"token": "wrong"}).status_code == 401
    assert c.post("/api/v1/session", json={"token": "test-token"}).status_code == 204
    assert c.get("/api/v1/workspace").status_code == 200
    assert c.post("/api/v1/handoffs", json=draft()).status_code == 201
    r = c.post("/api/v1/handoffs", json=draft(), headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "cross_site"
