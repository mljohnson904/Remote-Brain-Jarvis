"""Coding sessions in chat: Claude Code (Claude Agent SDK) and Codex (Codex CLI) as chat providers.

Unlike the model providers, these are agents: they read files, run commands and edit code. Each works in its own
Git worktree of the repo on its own branch (`agent/claude-code`, `agent/codex`), never on main, and keeps its own
conversation, so the frontend sends only the newest message plus the `session` id it got back.

Credentials: whatever the CLI on this machine is logged in with. `claude login` / `codex login` with a Claude or
ChatGPT subscription means no API key and no per-token bill. With `JARVIS_AGENT_USE_SUBSCRIPTION=true` (default)
the agents don't see ANTHROPIC_API_KEY / OPENAI_API_KEY, so a key set for the plain chat isn't used by mistake.

Events are the chat's (`text`, `done`, `error`) plus `session` {id, provider} and `tool` {name, summary}.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
from collections.abc import AsyncIterator, Callable
from pathlib import Path

from . import gitops
from .chat import sse
from .config import Settings

log = logging.getLogger("jarvis.agents")

AGENTS = {"claude-code": "Claude Code", "codex": "Codex"}
_locks = {name: asyncio.Lock() for name in AGENTS}

PREAMBLE = """You are working for the owner through the Jarvis app, in a Git worktree of their Remote Brain + Jarvis \
repository on branch `{branch}`. Follow AGENTS.md (and CLAUDE.md if you are Claude). Commit your work to this \
branch with clear messages. Never push to or merge into main, never force-push, and never edit memory/, active/, \
work/ or the governance files directly: write a proposal in proposals/ instead (see WRITING.md). Never commit \
credentials. Keep the owner informed in plain words: what you changed, what you checked, what is left.

The owner's request:
"""

# Shell commands an agent may not run from the app, whatever it decides.
BLOCKED = re.compile(r"git\s+push\b.*(\bmain\b|\bmaster\b|--force|\s-f\b)|git\s+(checkout|switch)\s+(main|master)\b"
                     r"|git\s+reset\s+--hard\s+origin/(main|master)|rm\s+-rf\s+/(\s|$)")


def available(name: str) -> bool:
    if name == "claude-code":
        try:
            import claude_agent_sdk  # noqa: F401  (bundles its own Claude Code CLI)
            return True
        except ImportError:
            return False
    return shutil.which("codex") is not None


def worktree(s: Settings, name: str) -> tuple[Path, str]:
    """The agent's checkout, created on first use from the brain's HEAD on branch agent/<name>."""
    branch = f"agent/{name}"
    path = s.data_path / "worktrees" / name
    if not (path / ".git").exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        exists = gitops.git(s.root, "branch", "--list", branch).strip()
        if exists:
            gitops.git(s.root, "worktree", "add", str(path), branch)
        else:
            gitops.git(s.root, "worktree", "add", "-b", branch, str(path), "HEAD")
    return path, branch


def agent_env(s: Settings) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("JARVIS_")}
    if s.agent_use_subscription:
        env.pop("ANTHROPIC_API_KEY", None)
        env.pop("OPENAI_API_KEY", None)
    return env


def short(text: str, n: int = 140) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


def tool_summary(name: str, data: dict) -> str:
    for key in ("command", "file_path", "path", "pattern", "query", "url", "description", "prompt"):
        if data.get(key):
            return short(data[key])
    return short(json.dumps(data)) if data else name


# ---------- Claude Code ----------
async def stream_claude_code(s: Settings, prompt: str, session: str | None) -> AsyncIterator[str]:
    from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions, ClaudeSDKError, PermissionResultAllow,
                                  PermissionResultDeny, ResultMessage, SystemMessage, TextBlock, ToolUseBlock, query)

    cwd, branch = worktree(s, "claude-code")

    async def guard(tool: str, data: dict, _ctx):
        if tool == "Bash" and BLOCKED.search(data.get("command", "")):
            return PermissionResultDeny(message="Jarvis doesn't let agents push to main, force-push or reset it.")
        return PermissionResultAllow()

    env = {}
    if s.agent_use_subscription:  # options.env can't remove a key, so blank it: Claude Code then uses its login
        env = {"ANTHROPIC_API_KEY": ""}
    options = ClaudeAgentOptions(
        cwd=str(cwd), resume=session, permission_mode="acceptEdits", can_use_tool=guard,
        setting_sources=["project"], model=s.agent_claude_model or None, env=env,
        max_turns=s.agent_max_turns,
    )
    text = prompt if session else PREAMBLE.format(branch=branch) + prompt
    sent_session = False
    try:
        async for msg in query(prompt=text, options=options):
            sid = getattr(msg, "session_id", None) or (msg.data.get("session_id") if isinstance(msg, SystemMessage) else None)
            if sid and not sent_session:
                sent_session = True
                yield sse("session", {"id": sid, "provider": "claude-code", "branch": branch})
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock) and block.text:
                        yield sse("text", {"text": block.text})
                    elif isinstance(block, ToolUseBlock):
                        yield sse("tool", {"name": block.name, "summary": tool_summary(block.name, block.input)})
            elif isinstance(msg, ResultMessage):
                if msg.is_error:
                    yield sse("error", {"message": short(msg.result or "Claude Code stopped with an error.", 400),
                                        "code": "agent_error", "provider": "claude-code"})
                    return
                usage = msg.usage or {}
                yield sse("done", {"provider": "claude-code", "session": msg.session_id, "branch": branch,
                                   "stop_reason": msg.stop_reason, "model": s.agent_claude_model,
                                   "usage": {"input_tokens": usage.get("input_tokens", 0),
                                             "output_tokens": usage.get("output_tokens", 0)}})
                return
    except ClaudeSDKError as e:
        log.warning("claude code failed: %s", e)
        yield sse("error", {"message": "Claude Code couldn't run. Is it logged in on the server (`claude login`)?",
                            "code": "agent_unavailable", "provider": "claude-code"})


# ---------- Codex ----------
def codex_args(s: Settings, cwd: Path, prompt: str, session: str | None) -> list[str]:
    args = ["codex", "exec", "--json", "--sandbox", "workspace-write", "-C", str(cwd)]
    if s.agent_codex_model:
        args += ["-m", s.agent_codex_model]
    return args + (["resume", session, prompt] if session else [prompt])


def codex_events(line: str, branch: str, state: dict) -> list[str]:
    """One JSONL event from `codex exec --json` -> zero or more Jarvis SSE strings."""
    try:
        ev = json.loads(line)
    except json.JSONDecodeError:
        return []
    kind, item = ev.get("type", ""), ev.get("item") or {}
    out = []
    if kind == "thread.started" and ev.get("thread_id"):
        state["session"] = ev["thread_id"]
        out.append(sse("session", {"id": ev["thread_id"], "provider": "codex", "branch": branch}))
    elif kind == "item.started" and item.get("type") == "command_execution":
        out.append(sse("tool", {"name": "command", "summary": short(item.get("command", ""))}))
    elif kind == "item.completed":
        t = item.get("type")
        if t == "agent_message" and item.get("text"):
            out.append(sse("text", {"text": item["text"]}))
        elif t == "file_change":
            paths = ", ".join(c.get("path", "") for c in item.get("changes", []))
            out.append(sse("tool", {"name": "edit", "summary": short(paths or "files changed")}))
        elif t == "mcp_tool_call":
            out.append(sse("tool", {"name": item.get("tool", "tool"), "summary": short(item.get("server", ""))}))
        elif t == "web_search":
            out.append(sse("tool", {"name": "web_search", "summary": short(item.get("query", ""))}))
    elif kind == "turn.completed":
        u = ev.get("usage") or {}
        state["done"] = True
        out.append(sse("done", {"provider": "codex", "session": state.get("session"), "branch": branch,
                                "stop_reason": "end_turn", "model": "",
                                "usage": {"input_tokens": u.get("input_tokens", 0),
                                          "output_tokens": u.get("output_tokens", 0)}}))
    elif kind in ("turn.failed", "error"):
        msg = (ev.get("error") or {}).get("message") or ev.get("message") or "Codex stopped with an error."
        state["done"] = True
        out.append(sse("error", {"message": short(msg, 400), "code": "agent_error", "provider": "codex"}))
    return out


async def stream_codex(s: Settings, prompt: str, session: str | None,
                       spawn: Callable | None = None) -> AsyncIterator[str]:
    cwd, branch = worktree(s, "codex")
    text = prompt if session else PREAMBLE.format(branch=branch) + prompt
    spawn = spawn or asyncio.create_subprocess_exec
    try:
        proc = await spawn(*codex_args(s, cwd, text, session), cwd=str(cwd), env=agent_env(s),
                           stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
                           stderr=asyncio.subprocess.PIPE)
    except FileNotFoundError:
        yield sse("error", {"message": "The Codex CLI isn't installed on the server.", "code": "agent_unavailable",
                            "provider": "codex"})
        return
    state: dict = {}
    async for raw in proc.stdout:
        for out in codex_events(raw.decode(errors="replace"), branch, state):
            yield out
    await proc.wait()
    if not state.get("done"):
        err = (await proc.stderr.read()).decode(errors="replace") if proc.stderr else ""
        hint = " Is it logged in on the server (`codex login`)?" if "auth" in err.lower() or "login" in err.lower() else ""
        yield sse("error", {"message": f"Codex exited without finishing.{hint}", "code": "agent_error",
                            "provider": "codex"})


async def stream(s: Settings, name: str, prompt: str, session: str | None) -> AsyncIterator[str]:
    """One turn, one at a time per agent (they share a worktree)."""
    lock = _locks[name]
    if lock.locked():
        yield sse("error", {"message": f"{AGENTS[name]} is still working on the last request.", "code": "busy",
                            "provider": name})
        return
    async with lock:
        try:
            worktree(s, name)
        except Exception as e:  # noqa: BLE001  (a git failure must end the stream cleanly)
            log.warning("worktree for %s failed: %s", name, e)
            yield sse("error", {"message": f"Couldn't prepare {AGENTS[name]}'s working copy of the repo.",
                                "code": "agent_unavailable", "provider": name})
            return
        gen = stream_claude_code(s, prompt, session) if name == "claude-code" else stream_codex(s, prompt, session)
        async for out in gen:
            yield out
