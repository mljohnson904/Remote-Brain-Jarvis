"""Run from backend/: pytest. Each test gets a throwaway git copy of the brain."""
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jarvis import config
from jarvis.main import app

REPO = Path(__file__).resolve().parents[2]
COPY = ["PROTOCOL.md", "WRITING.md", "README.md", "INDEX.md", "memory", "active", "work", "proposals",
        "research", "archive", "scripts", "agents"]


def run(cwd, *args):
    subprocess.run(args, cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def client(tmp_path, monkeypatch):
    for name in COPY:
        src = REPO / name
        (shutil.copytree if src.is_dir() else shutil.copy)(src, tmp_path / name)
    # Tests run on synthetic data: no real pending proposals or projects.
    for real in [*(tmp_path / "proposals").glob("*.md"), *(tmp_path / "active" / "projects").glob("*.md")]:
        if real.name != "README.md":
            real.unlink()
    run(tmp_path, "git", "init", "-q")
    run(tmp_path, "git", "-c", "user.name=t", "-c", "user.email=t@example.com", "add", "-A")
    run(tmp_path, "git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "init")
    run(tmp_path, "git", "config", "user.name", "Jarvis")
    run(tmp_path, "git", "config", "user.email", "jarvis@example.com")
    monkeypatch.setenv("JARVIS_BRAIN_ROOT", str(tmp_path))
    monkeypatch.setenv("JARVIS_API_TOKEN", "test-token")
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path.parent / f"{tmp_path.name}-data"))
    monkeypatch.setenv("JARVIS_ASSISTANT_TOKENS", "codex:codex-token,claude:claude-token")
    config.get_settings.cache_clear()
    c = TestClient(app, headers={"Authorization": "Bearer test-token"})
    c.root = tmp_path
    yield c
    config.get_settings.cache_clear()


def last_commit(root):
    return subprocess.run(["git", "log", "-1", "--format=%B"], cwd=root, capture_output=True, text=True).stdout


def test_auth_required(client):
    r = TestClient(app).get("/api/status")
    assert r.status_code == 401
    assert client.get("/api/health").json()["auth_required"] is True


def test_status_and_files(client):
    s = client.get("/api/status").json()
    assert s["autonomy"] == "paused" and s["pending_proposals"] == 0
    files = client.get("/api/files", params={"folder": "memory"}).json()["files"]
    assert any(f["path"] == "memory/profile.md" and f["approved"] for f in files)
    f = client.get("/api/files/memory/profile.md").json()
    assert f["frontmatter"]["name"] == "profile" and len(f["sha"]) == 40


def test_path_guards(client):
    assert client.get("/api/files/scripts/build_index.py").status_code == 403
    assert client.get("/api/files/memory/../../etc/passwd").status_code in (403, 404)
    assert client.get("/api/files", params={"folder": "scripts"}).status_code == 403


def proposal(**kw):
    body = dict(type="add", target="memory/preferences.md", question="Add a preference for concise answers?",
                change="Add '- Direct and concise.' under Communication.", basis='"Keep it short" (owner, chat)',
                proposed_content="---\nname: preferences\ndescription: How I like to work.\nupdated: 2026-12-10\n---\n\n- Direct and concise.\n")
    body.update(kw)
    return body


def test_proposal_approve_flow(client):
    original = (client.root / "memory/preferences.md").read_text()
    r = client.post("/api/proposals", json=proposal())
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    assert "RB-Auth: proposal" in last_commit(client.root)
    assert client.get("/api/status").json()["pending_proposals"] == 1
    detail = client.get(f"/api/proposals/{pid}").json()
    assert detail["proposed_content"].endswith("- Direct and concise.\n")
    assert detail["current_target"]["path"] == "memory/preferences.md"

    r = client.post(f"/api/proposals/{pid}/approve", json={"note": "yes, add it", "record_decision": True})
    assert r.status_code == 200, r.text
    msg = last_commit(client.root)
    assert "RB-Auth: approved" in msg and "RB-Tier: flag" in msg and "RB-Basis: verbatim" in msg
    assert "Direct and concise" in (client.root / "memory/preferences.md").read_text()
    assert not (client.root / "proposals" / f"{pid}.md").exists()
    assert "Approved: Add a preference" in (client.root / "active/decisions.md").read_text()

    hist = client.get("/api/history", params={"limit": 2}).json()["commits"]
    assert hist[0]["trailers"]["RB-Type"] == "add"

    change = hist[0]["trailers"]["RB-Change"]
    r = client.post("/api/undo", json={"change_id": change, "reason": "changed my mind"})
    assert r.status_code == 200, r.text
    assert (client.root / "memory/preferences.md").read_text() == original
    assert f"RB-Reverts: {change}" in last_commit(client.root)


def test_reject_records_decision(client):
    pid = client.post("/api/proposals", json=proposal()).json()["id"]
    r = client.post(f"/api/proposals/{pid}/reject", json={"reason": "not true"})
    assert r.status_code == 200
    assert "Rejected: Add a preference" in (client.root / "active/decisions.md").read_text()


def test_approve_needs_content_and_fresh_sha(client):
    pid = client.post("/api/proposals", json=proposal(proposed_content=None)).json()["id"]
    assert client.post(f"/api/proposals/{pid}/approve", json={}).status_code == 409
    r = client.post(f"/api/proposals/{pid}/approve", json={"content": "x\n", "expected_sha": "0" * 40})
    assert r.status_code == 409


def test_governance_and_target_rules(client):
    assert client.post("/api/proposals", json=proposal(target="PROTOCOL.md")).status_code == 403
    assert client.post("/api/proposals", json=proposal(target="scripts/x.md")).status_code == 403
    assert client.post("/api/proposals", json=proposal(target="PROTOCOL.md", type="governance")).status_code == 201


def test_sensitive_content_blocked(client):
    key = "sk-ant-" + "a" * 30
    r = client.post("/api/proposals", json=proposal(proposed_content=f"my key {key}\n"))
    assert r.status_code == 422
    assert key not in r.text


def test_autonomy_switch(client):
    r = client.put("/api/autonomy", json={"state": "on"})
    assert r.json()["autonomy"] == "on"
    assert client.get("/api/status").json()["autonomy"] == "on"
    assert "RB-Type: governance" in last_commit(client.root)
    client.put("/api/autonomy", json={"state": "paused"})
    assert client.get("/api/status").json()["autonomy"] == "paused"


def test_chat_context_and_validation(client):
    from jarvis.brain import Brain
    from jarvis.chat import build_system
    system, used = build_system(Brain(client.root), ["memory/profile.md", "scripts/build_index.py"])
    assert "PROTOCOL.md" in used and "scripts/build_index.py" not in used
    assert '<file path="memory/preferences.md">' in system
    r = client.post("/api/chat", json={"messages": [{"role": "assistant", "content": "hi"}]})
    assert r.status_code == 422


def test_chat_stream_without_credentials_ends_with_error(client, monkeypatch):
    for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(client.root / "no-config"))
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "hi"}]})
    if r.status_code == 503:
        return
    assert r.headers["content-type"].startswith("text/event-stream")
    assert r.text.startswith("event: context")
    assert "event: error" in r.text


def test_agents_folder_readable_not_writable(client):
    files = client.get("/api/files", params={"folder": "agents"}).json()["files"]
    assert any(f["path"] == "agents/claude/status.md" for f in files)
    assert all(not f["approved"] for f in files)
    assert client.post("/api/proposals", json=proposal(target="agents/claude/status.md")).status_code == 403


def test_providers_listed(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "placeholder")
    r = client.get("/api/providers").json()
    assert r["default"] == "claude"
    ids = {p["id"]: p for p in r["providers"]}
    assert set(ids) == {"claude", "chatgpt", "claude-code", "codex"} and ids["chatgpt"]["configured"] is True


def test_chat_rejects_unknown_provider(client):
    r = client.post("/api/chat", json={"provider": "gemini", "messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 422


def test_chatgpt_without_key_is_503(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    r = client.post("/api/chat", json={"provider": "chatgpt", "messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 503


def test_chatgpt_stream_switch(client, monkeypatch):
    from types import SimpleNamespace as NS

    import jarvis.main as main

    seen = {}

    class FakeStream:
        def __init__(self, chunks):
            self.chunks = chunks

        def __aiter__(self):
            return self._gen()

        async def _gen(self):
            for c in self.chunks:
                yield c

    class FakeCompletions:
        async def create(self, **kw):
            seen.update(kw)
            delta = lambda text, fin=None: NS(model="gpt-test", usage=None,
                                               choices=[NS(delta=NS(content=text), finish_reason=fin)])
            return FakeStream([delta("Hello "), delta("there", "stop"),
                               NS(model="gpt-test", choices=[], usage=NS(prompt_tokens=10, completion_tokens=2))])

    class FakeOpenAI:
        def __init__(self):
            self.chat = NS(completions=FakeCompletions())

    monkeypatch.setattr(main.openai, "AsyncOpenAI", FakeOpenAI)
    history = [{"role": "user", "content": "first, asked Claude"},
               {"role": "assistant", "content": "Claude's answer"},
               {"role": "user", "content": "now ChatGPT"}]
    r = client.post("/api/chat", json={"provider": "chatgpt", "messages": history})
    assert r.status_code == 200 and r.headers["x-jarvis-provider"] == "chatgpt"
    assert 'data: {"text": "Hello "}' in r.text and "event: done" in r.text
    assert '"provider": "chatgpt"' in r.text and '"output_tokens": 2' in r.text
    # The brain goes in as the system message; the whole conversation carries over across the switch.
    assert seen["messages"][0]["role"] == "system" and "<remote_brain>" in seen["messages"][0]["content"]
    assert [m["content"] for m in seen["messages"][1:]] == [m["content"] for m in history]
