"""Owner decisions on proposals. Shared by /api/proposals/{id}/approve|reject and PATCH /api/v1/proposals/{id}.

Callers hold `gitops.lock()`.
"""
from __future__ import annotations

from fastapi import HTTPException

from . import gitops
from .brain import Brain, Conflict, sensitive_findings, sha as sha_of, slugify, today
from .config import Settings


def guard_sensitive(b: Brain, text: str) -> list[str]:
    blocks, warns = sensitive_findings(b.root, text)
    if blocks:
        raise HTTPException(status_code=422, detail={
            "error": "sensitive", "message": "Content looks like it holds a credential or ID number. Remove it.",
            "findings": blocks})
    return warns


def approve(s: Settings, b: Brain, pid: str, *, content: str | None = None, expected_sha: str | None = None,
            note: str | None = None, record_decision: bool = False, project: str | None = None) -> dict:
    p = b.get_proposal(pid)
    content = content if content is not None else p.proposed_content
    if content is None:
        raise Conflict("This proposal has no proposed content. Send the final file content to approve it.")
    b.check_target(p.target, p.type)
    target_path = b.resolve(p.target)
    if expected_sha and target_path.is_file() and sha_of(target_path.read_text()) != expected_sha:
        raise Conflict("The target changed since you looked at it. Reload and review again.")
    warns = guard_sensitive(b, content)
    changed = [b.write_target(p.target, content)]
    if record_decision:
        changed.append(b.record_decision(project or "", f"Approved: {p.question}"))
    proposal_path = b.root / p.path
    proposal_path.unlink()
    rb_type = p.type if p.type in ("add", "correct", "remove", "archive", "governance") else "add"
    sha = gitops.commit(
        b.root, changed, removed=[proposal_path],
        subject=f"{rb_type}: {p.question[:60]}",
        why=f"the owner approved proposal {pid} in the Jarvis app",
        basis=f"\"{note}\" (owner, {today()}, Jarvis app)" if note else f"owner approved {pid}, {today()}, Jarvis app",
        trailers={"RB-Change": gitops.change_id(s.model_tag, slugify(pid)[11:41] or "approve"),
                  "RB-Model": s.model_tag, "RB-Type": rb_type,
                  "RB-Tier": "flag" if p.target.startswith("memory/") else "act",
                  "RB-Basis": "verbatim" if note else "endorsed", "RB-Auth": "approved"},
        sync=s.git_sync)
    return {"approved": pid, "target": p.target, "commit": sha, "warnings": warns, "proposal": p}


def reject(s: Settings, b: Brain, pid: str, *, reason: str | None = None, record_decision: bool = True,
           project: str | None = None) -> dict:
    p = b.get_proposal(pid)
    proposal_path = b.root / p.path
    proposal_path.unlink()
    changed = []
    if record_decision:
        why = f" ({reason.strip()})" if reason else ""
        changed.append(b.record_decision(project or "", f"Rejected: {p.question}{why}"))
    sha = gitops.commit(
        b.root, changed, removed=[proposal_path],
        subject=f"remove: reject proposal {pid[:50]}",
        why=reason or "the owner rejected the proposal",
        basis=f"owner rejected {pid}, {today()}, Jarvis app",
        trailers={"RB-Change": gitops.change_id(s.model_tag, "reject-" + slugify(pid)[11:35]),
                  "RB-Model": s.model_tag, "RB-Type": "remove", "RB-Tier": "act",
                  "RB-Basis": "verbatim", "RB-Auth": "approved"},
        sync=s.git_sync)
    return {"rejected": pid, "commit": sha, "proposal": p}
