"""Jarvis API: a backend over the Remote Brain. Run: uvicorn jarvis.main:app --reload (from backend/)."""
from __future__ import annotations

import secrets
from typing import Literal

import os
from pathlib import Path

import anthropic
import openai
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import gitops
from .brain import Brain, BrainError, Conflict, sensitive_findings, sha as sha_of, slugify, today
from .chat import build_system, stream_chatgpt, stream_claude
from .config import Settings, get_settings
from .gitops import GitError

app = FastAPI(
    title="Jarvis API",
    version="0.1.0",
    description="Backend for the Jarvis app over a Remote Brain repository. See backend/API.md.",
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(BrainError)
async def brain_error(_: Request, exc: BrainError):
    return JSONResponse(status_code=exc.status, content={"error": type(exc).__name__.lower(), "message": str(exc)})


@app.exception_handler(GitError)
async def git_error(_: Request, exc: GitError):
    return JSONResponse(status_code=500, content={"error": "git", "message": str(exc)})


# ---------- dependencies ----------
def settings() -> Settings:
    return get_settings()


def require_token(authorization: str | None = Header(default=None), s: Settings = Depends(settings)) -> None:
    if not s.api_token:
        return  # local dev: no token configured
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not secrets.compare_digest(token, s.api_token):
        raise HTTPException(status_code=401, detail="Missing or invalid bearer token.")


def brain(s: Settings = Depends(settings)) -> Brain:
    return Brain(s.root)


auth = [Depends(require_token)]


# ---------- models ----------
class ProposalIn(BaseModel):
    type: Literal["add", "correct", "remove", "archive", "governance"]
    target: str = Field(examples=["memory/preferences.md"])
    question: str = Field(min_length=1, description="What the owner needs to decide, in one or two sentences.")
    change: str = Field(min_length=1, description="The exact change if they say yes.")
    basis: str = Field(min_length=1, description="What the owner said, in their words, and what makes it uncertain.")
    why_owner: Literal["interpretation", "contradiction", "research promotion", "major decision",
                       "governance", "unsure"] = "unsure"
    source: str = "jarvis"
    proposed_content: str | None = Field(
        default=None, description="Full new content of the target file. Lets the owner approve with one click.")
    slug: str | None = None


class ApproveIn(BaseModel):
    content: str | None = Field(default=None, description="Final file content; overrides the proposal's own.")
    expected_sha: str | None = Field(default=None, description="sha of the target as the owner last saw it.")
    note: str | None = Field(default=None, description="Owner's words when approving; used as the commit basis.")
    record_decision: bool = False
    project: str | None = None


class RejectIn(BaseModel):
    reason: str | None = None
    record_decision: bool = True
    project: str | None = None


class AutonomyIn(BaseModel):
    state: Literal["on", "paused"]


class UndoIn(BaseModel):
    change_id: str
    reason: str | None = None


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)


class ChatIn(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1)
    provider: Literal["claude", "chatgpt"] | None = Field(
        default=None, description="Who answers. Omit for the server default (GET /api/providers).")
    files: list[str] = Field(default_factory=list, description="Extra brain files to include as context.")


# ---------- helpers ----------
def _guard_sensitive(b: Brain, text: str) -> list[str]:
    blocks, warns = sensitive_findings(b.root, text)
    if blocks:
        raise HTTPException(status_code=422, detail={
            "error": "sensitive", "message": "Content looks like it holds a credential or ID number. Remove it.",
            "findings": blocks})
    return warns


def _sync(s: Settings, b: Brain) -> None:
    if s.git_sync:
        gitops.pull(b.root)


# ---------- routes ----------
@app.get("/api/health")
def health(s: Settings = Depends(settings)):
    return {"ok": True, "brain_root_exists": s.root.is_dir(), "auth_required": bool(s.api_token)}


@app.get("/api/status", dependencies=auth)
def status(b: Brain = Depends(brain)):
    files = b.list_files()
    overdue = [f["path"] for f in files if f["review_by"] and f["review_by"][:10] < today()
               and f["review_by"][:1].isdigit()]
    return {
        "autonomy": b.autonomy(),
        "pending_proposals": len(b.list_proposals()),
        "files": len(files),
        "overdue_reviews": overdue,
        "last_change": (gitops.history(b.root, limit=1) or [None])[0],
    }


@app.get("/api/files", dependencies=auth)
def list_files(folder: str | None = Query(default=None), b: Brain = Depends(brain)):
    return {"files": b.list_files(folder)}


@app.get("/api/files/{path:path}", dependencies=auth)
def read_file(path: str, b: Brain = Depends(brain)):
    return b.read(path)


@app.get("/api/proposals", dependencies=auth)
def list_proposals(b: Brain = Depends(brain)):
    return {"proposals": [p.summary() for p in b.list_proposals()]}


@app.get("/api/proposals/{pid}", dependencies=auth)
def get_proposal(pid: str, b: Brain = Depends(brain)):
    p = b.get_proposal(pid)
    current = None
    if p.target:
        try:
            current = b.read(p.target)
        except BrainError:
            current = None
    return {**p.summary(), "current_target": current}


@app.post("/api/proposals", status_code=201, dependencies=auth)
def create_proposal(body: ProposalIn, s: Settings = Depends(settings), b: Brain = Depends(brain)):
    warns = _guard_sensitive(b, "\n".join(filter(None, [body.question, body.change, body.basis, body.proposed_content])))
    with gitops.lock():
        _sync(s, b)
        path = b.write_proposal(**body.model_dump())
        pid = path.stem
        sha = gitops.commit(
            b.root, [path], subject=f"propose: {body.question[:60]}",
            why="a change that needs the owner's decision", basis=body.basis.splitlines()[0][:200],
            trailers={"RB-Change": gitops.change_id(body.source, "propose-" + slugify(body.slug or body.question)[:30]),
                      "RB-Model": body.source, "RB-Type": body.type, "RB-Tier": "act",
                      "RB-Basis": "verbatim", "RB-Auth": "proposal"},
            sync=s.git_sync)
    return {**b.get_proposal(pid).summary(), "commit": sha, "warnings": warns}


@app.post("/api/proposals/{pid}/approve", dependencies=auth)
def approve_proposal(pid: str, body: ApproveIn, s: Settings = Depends(settings), b: Brain = Depends(brain)):
    with gitops.lock():
        _sync(s, b)
        p = b.get_proposal(pid)
        content = body.content if body.content is not None else p.proposed_content
        if content is None:
            raise Conflict("This proposal has no proposed content. Send the final file content to approve it.")
        b.check_target(p.target, p.type)
        target_path = b.resolve(p.target)
        if body.expected_sha and target_path.is_file():
            if sha_of(target_path.read_text()) != body.expected_sha:
                raise Conflict("The target changed since you looked at it. Reload and review again.")
        warns = _guard_sensitive(b, content)
        changed = [b.write_target(p.target, content)]
        if body.record_decision:
            changed.append(b.record_decision(body.project or "", p.question))
        proposal_path = b.root / p.path
        proposal_path.unlink()
        rb_type = p.type if p.type in ("add", "correct", "remove", "archive", "governance") else "add"
        sha = gitops.commit(
            b.root, changed, removed=[proposal_path],
            subject=f"{rb_type}: {p.question[:60]}",
            why=f"the owner approved proposal {pid} in the Jarvis app",
            basis=f"\"{body.note}\" (owner, {today()}, Jarvis app)" if body.note else f"owner approved {pid}, {today()}, Jarvis app",
            trailers={"RB-Change": gitops.change_id(s.model_tag, slugify(pid)[11:41] or "approve"),
                      "RB-Model": s.model_tag, "RB-Type": rb_type,
                      "RB-Tier": "flag" if p.target.startswith("memory/") else "act",
                      "RB-Basis": "verbatim" if body.note else "endorsed", "RB-Auth": "approved"},
            sync=s.git_sync)
    return {"approved": pid, "target": p.target, "commit": sha, "warnings": warns}


@app.post("/api/proposals/{pid}/reject", dependencies=auth)
def reject_proposal(pid: str, body: RejectIn, s: Settings = Depends(settings), b: Brain = Depends(brain)):
    with gitops.lock():
        _sync(s, b)
        p = b.get_proposal(pid)
        proposal_path = b.root / p.path
        proposal_path.unlink()
        changed = []
        if body.record_decision:
            reason = f" ({body.reason.strip()})" if body.reason else ""
            changed.append(b.record_decision(body.project or "", f"Rejected: {p.question}{reason}"))
        sha = gitops.commit(
            b.root, changed, removed=[proposal_path],
            subject=f"remove: reject proposal {pid[:50]}",
            why=body.reason or "the owner rejected the proposal",
            basis=f"owner rejected {pid}, {today()}, Jarvis app",
            trailers={"RB-Change": gitops.change_id(s.model_tag, "reject-" + slugify(pid)[11:35]),
                      "RB-Model": s.model_tag, "RB-Type": "remove", "RB-Tier": "act",
                      "RB-Basis": "verbatim", "RB-Auth": "approved"},
            sync=s.git_sync)
    return {"rejected": pid, "commit": sha}


@app.put("/api/autonomy", dependencies=auth)
def set_autonomy(body: AutonomyIn, s: Settings = Depends(settings), b: Brain = Depends(brain)):
    """Owner-only switch (PROTOCOL.md). The app must only call this on the owner's explicit action."""
    with gitops.lock():
        _sync(s, b)
        if b.autonomy() == body.state:
            return {"autonomy": body.state, "commit": None}
        path = b.set_autonomy(body.state)
        verb = "resume" if body.state == "on" else "pause"
        sha = gitops.commit(
            b.root, [path], subject=f"governance: {verb} autonomy",
            why=f"the owner chose to {verb} autonomy", basis=f"\"{verb} autonomy\" (owner, {today()}, Jarvis app)",
            trailers={"RB-Change": gitops.change_id(s.model_tag, f"{verb}-autonomy"), "RB-Model": s.model_tag,
                      "RB-Type": "governance", "RB-Tier": "flag", "RB-Basis": "verbatim", "RB-Auth": "approved"},
            sync=s.git_sync)
    return {"autonomy": body.state, "commit": sha}


@app.get("/api/history", dependencies=auth)
def history(limit: int = Query(default=50, ge=1, le=500), path: str | None = None, b: Brain = Depends(brain)):
    return {"commits": gitops.history(b.root, limit=limit, path=path)}


@app.post("/api/undo", dependencies=auth)
def undo(body: UndoIn, s: Settings = Depends(settings), b: Brain = Depends(brain)):
    with gitops.lock():
        _sync(s, b)
        sha = gitops.revert_change(b.root, body.change_id, reason=body.reason or "", model=s.model_tag, sync=s.git_sync)
    return {"undone": body.change_id, "commit": sha}


def _claude_configured() -> bool:
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    cfg = os.environ.get("ANTHROPIC_CONFIG_DIR") or Path.home() / ".config" / "anthropic"
    return Path(cfg).is_dir() and any(Path(cfg).iterdir())


@app.get("/api/providers", dependencies=auth)
def providers(s: Settings = Depends(settings)):
    """The chat destinations the app can switch between. `configured` is a best-effort credentials check."""
    return {
        "default": s.default_provider,
        "providers": [
            {"id": "claude", "label": "Claude", "model": s.chat_model, "configured": _claude_configured()},
            {"id": "chatgpt", "label": "ChatGPT", "model": s.openai_model,
             "configured": bool(os.environ.get("OPENAI_API_KEY"))},
        ],
    }


@app.post("/api/chat", dependencies=auth)
async def chat(body: ChatIn, s: Settings = Depends(settings), b: Brain = Depends(brain)):
    if body.messages[-1].role != "user":
        raise HTTPException(status_code=422, detail="The last message must be from the user.")
    system, used = build_system(b, body.files)
    messages = [m.model_dump() for m in body.messages]
    provider = body.provider or s.default_provider
    if provider == "chatgpt":
        try:
            oai = openai.AsyncOpenAI()
        except openai.OpenAIError:
            raise HTTPException(status_code=503, detail="The server has no OpenAI credentials configured.")
        gen = stream_chatgpt(oai, model=s.openai_model, system=system, messages=messages, context_files=used)
    else:
        try:
            client = anthropic.AsyncAnthropic()
        except anthropic.AnthropicError:
            raise HTTPException(status_code=503, detail="The server has no Anthropic credentials configured.")
        gen = stream_claude(client, model=s.chat_model, effort=s.chat_effort, max_tokens=s.chat_max_tokens,
                            system=system, messages=messages, context_files=used)
    return StreamingResponse(
        gen,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "X-Jarvis-Provider": provider},
    )
