"""Coding-session providers (Claude Code, Codex). No real CLI or model is called."""
import asyncio
import json

from jarvis import agents
from jarvis.config import get_settings

from .test_api import client  # noqa: F401  (fixture)


def events(body: str):
    out = []
    for chunk in body.strip().split("\n\n"):
        lines = dict(ln.split(": ", 1) for ln in chunk.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


class FakeProc:
    def __init__(self, lines, rc=0):
        async def gen():
            for ln in lines:
                yield (json.dumps(ln) + "\n").encode()
        self.stdout, self.stderr, self.rc = gen(), None, rc

    async def wait(self):
        return self.rc


CODEX_RUN = [
    {"type": "thread.started", "thread_id": "th-123"},
    {"type": "turn.started"},
    {"type": "item.started", "item": {"id": "1", "type": "command_execution", "command": "pytest -q"}},
    {"type": "item.completed", "item": {"id": "2", "type": "file_change", "changes": [{"path": "backend/x.py", "kind": "update"}]}},
    {"type": "item.completed", "item": {"id": "3", "type": "agent_message", "text": "Done: fixed x."}},
    {"type": "turn.completed", "usage": {"input_tokens": 1200, "cached_input_tokens": 0, "output_tokens": 300}},
]


def test_providers_list_agents(client):
    ps = client.get("/api/providers").json()["providers"]
    kinds = {p["id"]: p["kind"] for p in ps}
    assert kinds == {"claude": "model", "chatgpt": "model", "claude-code": "agent", "codex": "agent"}


def test_codex_stream_and_resume(client, monkeypatch):
    calls = []

    async def spawn(*args, **kw):
        calls.append((args, kw))
        return FakeProc(CODEX_RUN)

    orig = agents.stream_codex
    monkeypatch.setattr(agents, "stream_codex", lambda s, p, sess: orig(s, p, sess, spawn=spawn))
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-be-hidden")
    r = client.post("/api/chat", json={"provider": "codex", "messages": [
        {"role": "user", "content": "old"}, {"role": "assistant", "content": "x"}, {"role": "user", "content": "fix x"}]})
    ev = events(r.text)
    assert [e for e, _ in ev] == ["session", "tool", "tool", "text", "done"]
    assert ev[0][1] == {"id": "th-123", "provider": "codex", "branch": "agent/codex"}
    assert ev[-1][1]["session"] == "th-123" and ev[-1][1]["usage"] == {"input_tokens": 1200, "output_tokens": 300}
    args, kw = calls[0]
    assert args[-1].endswith("fix x") and "old" not in args[-1] and "branch `agent/codex`" in args[-1]
    assert "OPENAI_API_KEY" not in kw["env"]  # subscription login, not the key
    wt = client.root.parent / f"{client.root.name}-data" / "worktrees" / "codex"
    assert kw["cwd"] == str(wt) and (wt / "PROTOCOL.md").exists()
    # Second turn resumes the same session and sends only the new message.
    client.post("/api/chat", json={"provider": "codex", "session": "th-123",
                                   "messages": [{"role": "user", "content": "now test it"}]})
    args, _ = calls[1]
    assert args[-3:] == ("resume", "th-123", "now test it")


def test_codex_failure_and_exit(client, monkeypatch):
    async def spawn_fail(*a, **k):
        return FakeProc([{"type": "thread.started", "thread_id": "t"}, {"type": "turn.failed", "error": {"message": "quota"}}])

    async def spawn_quit(*a, **k):
        return FakeProc([], rc=1)

    s = get_settings()
    out = asyncio.run(_collect(agents.stream_codex(s, "hi", None, spawn=spawn_fail)))
    assert events("".join(out))[-1] == ("error", {"message": "quota", "code": "agent_error", "provider": "codex"})
    out = asyncio.run(_collect(agents.stream_codex(s, "hi", None, spawn=spawn_quit)))
    assert events("".join(out))[-1][0] == "error"


async def _collect(gen):
    return [x async for x in gen]


def test_blocked_commands():
    for bad in ("git push origin main", "git push --force origin agent/codex", "git push -f", "git checkout main",
                "git reset --hard origin/main", "rm -rf / "):
        assert agents.BLOCKED.search(bad), bad
    for ok in ("git push -u origin agent/claude-code", "git commit -m 'fix main menu'", "pytest -q", "git status"):
        assert not agents.BLOCKED.search(ok), ok


def test_agent_busy(client, monkeypatch):
    async def run():
        lock = agents._locks["codex"]
        await lock.acquire()
        try:
            return [x async for x in agents.stream(get_settings(), "codex", "hi", None)]
        finally:
            lock.release()
    out = asyncio.run(run())
    assert events("".join(out))[0][1]["code"] == "busy"


def test_claude_code_stream(client, monkeypatch):
    import claude_agent_sdk as sdk
    seen = {}

    async def fake_query(*, prompt, options):
        seen["prompt"], seen["options"] = prompt, options
        yield sdk.SystemMessage(subtype="init", data={"session_id": "cc-1"})
        yield sdk.AssistantMessage(content=[sdk.TextBlock(text="Looking."),
                                            sdk.ToolUseBlock(id="t1", name="Bash", input={"command": "pytest -q"})],
                                   model="m")
        yield sdk.ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=2,
                                session_id="cc-1", usage={"input_tokens": 10, "output_tokens": 5}, result="ok")

    monkeypatch.setattr(sdk, "query", fake_query)
    r = client.post("/api/chat", json={"provider": "claude-code", "messages": [{"role": "user", "content": "run tests"}]})
    ev = events(r.text)
    assert [e for e, _ in ev] == ["session", "text", "tool", "done"]
    assert ev[0][1]["id"] == "cc-1" and ev[2][1] == {"name": "Bash", "summary": "pytest -q"}
    assert ev[-1][1]["usage"] == {"input_tokens": 10, "output_tokens": 5}
    o = seen["options"]
    assert o.permission_mode == "acceptEdits" and o.resume is None and o.env == {"ANTHROPIC_API_KEY": ""}
    assert o.cwd.endswith("worktrees/claude-code") and seen["prompt"].endswith("run tests")
    deny = asyncio.run(o.can_use_tool("Bash", {"command": "git push origin main"}, None))
    assert isinstance(deny, sdk.PermissionResultDeny)
    assert isinstance(asyncio.run(o.can_use_tool("Edit", {"file_path": "x"}, None)), sdk.PermissionResultAllow)
