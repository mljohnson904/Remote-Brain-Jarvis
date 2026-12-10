"""/api/v1: the workspace snapshot API the Codex frontend is built against.

Contract: docs/claude-backend-handoff.md and frontend/src/types.ts (summarised in backend/API.md).
Every successful response is a full `Workspace` snapshot. Errors are `{"error": {"code", "message"}}`.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import re
import secrets
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import board, gitops, review
from .brain import Brain, BrainError, NotFound, parse_frontmatter
from .config import Settings, get_settings
from .store import Store, now

router = APIRouter(prefix="/api/v1", tags=["workspace (v1)"])

SESSION_COOKIE = "jarvis_session"
PROJECT_STATUSES = ("active", "review", "planned")
PROJECT_CATEGORIES = ("product", "engineering", "operations")
LIMITS = {"title": 120, "summary": 4000, "nextAction": 2000, "reference": 500}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


# ---------- auth ----------
def actor(request: Request, authorization: str | None = Header(default=None),
          jarvis_session: str | None = Cookie(default=None), s: Settings = Depends(get_settings)) -> str:
    """Who is calling: "owner", "codex" or "claude". Bound to the credential, never to the request body."""
    if not s.api_token:
        return "owner"  # local dev with no token configured
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        token = jarvis_session or ""
        if token and request.method not in ("GET", "HEAD") and not _same_origin(request, s):
            raise ApiError(403, "cross_site", "This request came from another site.")
    if token and secrets.compare_digest(token, s.api_token):
        return "owner"
    for known, name in s.assistants.items():
        if token and secrets.compare_digest(token, known):
            return name
    raise ApiError(401, "unauthenticated", "Sign in to the workspace.")


def _same_origin(request: Request, s: Settings) -> bool:
    origin = request.headers.get("origin")
    if origin is None:
        return request.headers.get("sec-fetch-site", "same-origin") in ("same-origin", "none")
    host = request.headers.get("host", "")
    return origin.split("://", 1)[-1] == host or origin in s.origins


def deps(s: Settings = Depends(get_settings)) -> tuple[Settings, Brain, Store]:
    return s, Brain(s.root), Store(s.data_path)


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Vary"] = "Authorization, Cookie"


# ---------- snapshot ----------
def iso(value: str | None, fallback: str) -> str:
    if value and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
        return f"{value.strip()}T00:00:00+00:00"
    return fallback


def file_date(b: Brain, p: Path) -> str:
    out = gitops.git(b.root, "log", "-1", "--format=%aI", "--", str(p), check=False).strip()
    if out:
        return out
    return dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc).isoformat(timespec="seconds")


def strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S).strip()


def sections(body: str) -> dict[str, str]:
    return {k.strip().lower(): v.strip() for k, v in re.findall(r"^## ([^\n]+)\n(.*?)(?=^## |\Z)", body, re.S | re.M)}


def projects(b: Brain) -> list[dict]:
    out = []
    d = b.root / "active" / "projects"
    for p in sorted(d.glob("*.md")) if d.is_dir() else []:
        if p.name == "README.md":
            continue
        meta, body = parse_frontmatter(p.read_text(errors="replace"))
        body = strip_comments(body)
        secs = sections(body)
        nxt = meta.get("next_action") or secs.get("next action", "").split("\n")[0].lstrip("- ").strip()
        if not nxt:
            status_sec = next((v for k, v in secs.items() if k.startswith("status")), "")
            nxt = next((ln.lstrip("- ").strip() for ln in status_sec.splitlines() if "next" in ln.lower()), "")
        out.append({
            "id": p.stem,
            "name": meta.get("title") or meta.get("name") or p.stem.replace("-", " ").title(),
            "description": meta.get("description", ""),
            "status": meta.get("status") if meta.get("status") in PROJECT_STATUSES else "active",
            "category": meta.get("category") if meta.get("category") in PROJECT_CATEGORIES else "product",
            "nextAction": nxt,
            "updatedAt": iso(meta.get("updated"), file_date(b, p)),
        })
    return sorted(out, key=lambda x: x["updatedAt"], reverse=True)


def memory(b: Brain) -> list[dict]:
    paths = []
    for folder, category in (("memory", "preference"), ("active", "decision")):
        base = b.root / folder
        for p in sorted(base.rglob("*.md")) if base.is_dir() else []:
            rel = b.rel(p)
            if p.name == "README.md" or rel == "active/open-questions.md":
                continue
            cat = "project" if rel.startswith("active/projects/") else category
            paths.append((p, rel, cat))
    out = []
    for p, rel, cat in paths:
        meta, body = parse_frontmatter(p.read_text(errors="replace"))
        content = strip_comments(body)
        if not content:
            continue  # an empty template file isn't memory yet
        out.append({
            "id": rel, "projectId": p.stem if cat == "project" else None,
            "title": meta.get("title") or (meta.get("name") or p.stem).replace("-", " ").capitalize(),
            "category": cat, "path": rel, "content": content,
            "updatedAt": iso(meta.get("updated"), file_date(b, p)),
        })
    return out


def author_of(source: str) -> str:
    return "codex" if source.lower() in ("codex", "chatgpt", "openai", "gpt") else "claude"


def proposal_view(b: Brain, p, status: str = "pending", default_project: str = "") -> dict:
    """`projectId`: the proposal's `project:` frontmatter, else the project file it targets, else the newest project."""
    meta, _ = parse_frontmatter(p.raw)
    target_project = Path(p.target).stem if p.target.startswith("active/projects/") else ""
    slug = re.sub(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+-", "", p.id)
    return {
        "id": p.id, "projectId": meta.get("project") or target_project or default_project,
        "title": (slug.replace("-", " ").capitalize() or p.question)[:120],
        "summary": p.question, "change": p.change, "target": p.target,
        "author": author_of(p.source), "status": status,
        "createdAt": iso(p.created, file_date(b, b.root / p.path)),
    }


def revision(b: Brain) -> str:
    head = gitops.git(b.root, "rev-parse", "HEAD", check=False).strip()
    pending = "".join(f"{p.id}:{p.sha}" for p in b.list_proposals())
    return hashlib.sha1(f"{head}|{pending}".encode()).hexdigest()[:16]


def handoffs(b: Brain, projs: list[dict]) -> list[dict]:
    """agents/HANDOFF.md, newest first. Python's sort is stable, so file order breaks same-day ties."""
    items = board.parse(b.root, projs[0]["id"] if projs else "")
    return sorted(items, key=lambda h: h["createdAt"], reverse=True)


def board_commit(s: Settings, b: Brain, who: str, subject: str, slug: str) -> str:
    return gitops.commit(
        b.root, [b.root / board.BOARD], subject=f"maintain: {subject}"[:72],
        why=f"{who} updated the handoff board in the Jarvis dashboard",
        basis=f"{who}, {now()[:10]}, Jarvis dashboard",
        trailers={"RB-Change": gitops.change_id(who, slug), "RB-Model": who, "RB-Type": "maintain",
                  "RB-Tier": "act", "RB-Basis": "endorsed",
                  "RB-Auth": "approved" if who == "owner" else "autonomous"},
        sync=s.git_sync)


def snapshot(b: Brain, st: Store) -> dict:
    projs = projects(b)
    default = projs[0]["id"] if projs else ""
    pending = [proposal_view(b, p, default_project=default) for p in b.list_proposals()]
    reviewed = st.load("reviews")
    pending_ids = {p["id"] for p in pending}
    proposals = pending + [r for r in reviewed if r["id"] not in pending_ids]
    return {
        "revision": revision(b),
        "projects": projs,
        "handoffs": handoffs(b, projs),
        "proposals": sorted(proposals, key=lambda p: p["createdAt"], reverse=True),
        "memory": memory(b),
        "activity": st.load("activity"),
    }


# ---------- models ----------
class HandoffDraftIn(BaseModel):
    projectId: str
    title: str
    from_: str = Field(alias="from")
    to: str
    summary: str
    nextAction: str
    reference: str = ""


class HandoffStatusIn(BaseModel):
    status: Literal["open", "complete"]


class ProposalReviewIn(BaseModel):
    status: Literal["approved", "rejected"]
    revision: str


class SessionIn(BaseModel):
    token: str


# ---------- routes ----------
@router.get("/workspace", dependencies=[Depends(no_store)])
def get_workspace(_: str = Depends(actor), d=Depends(deps)):
    s, b, st = d
    if s.git_sync:
        gitops.pull(b.root)
    return snapshot(b, st)


@router.post("/handoffs", status_code=201, dependencies=[Depends(no_store)])
def create_handoff(body: HandoffDraftIn, who: str = Depends(actor), d=Depends(deps)):
    s, b, st = d
    draft = {k: v.strip() for k, v in body.model_dump(by_alias=True).items()}
    if draft["from"] not in ("codex", "claude") or draft["to"] not in ("codex", "claude") or draft["from"] == draft["to"]:
        raise ApiError(400, "invalid_direction", "A handoff goes from Codex to Claude or from Claude to Codex.")
    for name in ("title", "summary", "nextAction"):
        if not draft[name]:
            raise ApiError(400, "missing_field", "Enter a project, title, summary, and next action.")
    for name, limit in LIMITS.items():
        if len(draft[name]) > limit:
            raise ApiError(400, "too_long", f"The {name} can be at most {limit} characters.")
    if draft["projectId"] not in {p["id"] for p in projects(b)}:
        raise ApiError(400, "unknown_project", "Choose a project from this workspace.")
    review.guard_sensitive(b, "\n".join(draft.values()))
    with gitops.lock(), st.lock():
        if s.git_sync:
            gitops.pull(b.root)
        hid = board.add(b.root, date=now()[:10], frm=draft["from"], to=draft["to"], project=draft["projectId"],
                        title=draft["title"], summary=draft["summary"], next_action=draft["nextAction"],
                        reference=draft["reference"])
        board_commit(s, b, who, f"handoff {draft['from']} to {draft['to']}: {draft['title']}", "handoff-" + hid)
        st.log(who, f"Created a handoff for {draft['to'].capitalize()}", "handoff", hid)
    return snapshot(b, st)


@router.patch("/handoffs/{hid}", dependencies=[Depends(no_store)])
def update_handoff(hid: str, body: HandoffStatusIn, who: str = Depends(actor), d=Depends(deps)):
    s, b, st = d
    with gitops.lock(), st.lock():
        if s.git_sync:
            gitops.pull(b.root)
        try:
            changed = board.set_status(b.root, hid, body.status)
        except KeyError:
            raise ApiError(404, "not_found", "This handoff is no longer available.")
        if changed:
            verb = "complete" if body.status == "complete" else "reopen"
            board_commit(s, b, who, f"{verb} handoff {hid}", f"{verb}-handoff-{hid}")
            st.log(who, "Completed a handoff" if body.status == "complete" else "Reopened a handoff", "handoff", hid)
    return snapshot(b, st)


@router.patch("/proposals/{pid}", dependencies=[Depends(no_store)])
def review_proposal(pid: str, body: ProposalReviewIn, who: str = Depends(actor), d=Depends(deps)):
    s, b, st = d
    if who != "owner":
        raise ApiError(403, "owner_only", "Only the owner can approve or reject proposals.")
    with gitops.lock(), st.lock():
        if s.git_sync:
            gitops.pull(b.root)
        try:
            p = b.get_proposal(pid)
        except NotFound:
            if any(r["id"] == pid for r in st.load("reviews")):
                raise ApiError(409, "not_pending", "This proposal has already been reviewed.")
            raise ApiError(404, "not_found", "This proposal is no longer available.")
        if body.revision != revision(b):
            raise ApiError(409, "stale_revision", "Refresh the workspace and review this proposal again.")
        projs = projects(b)
        view = proposal_view(b, p, body.status, projs[0]["id"] if projs else "")
        if body.status == "approved":
            r = review.approve(s, b, pid, record_decision=True, project=view["projectId"])
        else:
            r = review.reject(s, b, pid, record_decision=True, project=view["projectId"])
        view.update(reviewedAt=now(), commit=r["commit"])
        st.save("reviews", [view, *st.load("reviews")])
        st.log(who, "Approved a proposal" if body.status == "approved" else "Rejected a proposal", "proposal", pid)
    return snapshot(b, st)


@router.post("/session", status_code=204)
def start_session(body: SessionIn, response: Response, s: Settings = Depends(get_settings)):
    """Exchange a token for an HttpOnly, SameSite=Strict cookie, so the browser never stores the token."""
    known = [s.api_token, *s.assistants]
    if s.api_token and not any(secrets.compare_digest(body.token, k) for k in known):
        raise ApiError(401, "unauthenticated", "That token isn't valid.")
    response.set_cookie(SESSION_COOKIE, body.token, httponly=True, samesite="strict", secure=True,
                        max_age=60 * 60 * 24 * 30, path="/api")


@router.delete("/session", status_code=204)
def end_session(response: Response):
    response.delete_cookie(SESSION_COOKIE, path="/api")


# ---------- errors in the v1 shape ----------
def v1_error(status: int, code: str, message: str):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}},
                        headers={"Cache-Control": "no-store"})


def install(app) -> None:
    from fastapi.exceptions import RequestValidationError
    from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
    from starlette.exceptions import HTTPException as StarletteHTTPException

    app.include_router(router)

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return v1_error(exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        if request.url.path.startswith("/api/v1/"):
            return v1_error(400, "invalid_input", "Check the request and try again.")
        return await request_validation_exception_handler(request, exc)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        if request.url.path.startswith("/api/v1/"):
            detail = exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
            code = detail.get("error") or {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "error")
            return v1_error(exc.status_code, code, detail.get("message", "Request failed."))
        return await http_exception_handler(request, exc)


def brain_error_v1(request: Request, exc: BrainError):
    """Called from main's BrainError handler for /api/v1 paths."""
    code = re.sub(r"(?<!^)(?=[A-Z])", "_", type(exc).__name__).lower()
    return v1_error(exc.status, code, str(exc))
