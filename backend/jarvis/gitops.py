"""Git commits in WRITING.md's format, and history read back from the RB- trailers."""
from __future__ import annotations

import datetime as dt
import re
import subprocess
import threading
from pathlib import Path

from .brain import Conflict

_lock = threading.Lock()


class GitError(Exception):
    status = 500


def git(root: Path, *args: str, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise GitError(f"git {args[0]} failed: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout


def change_id(model: str, slug: str) -> str:
    return f"{dt.date.today():%Y%m%d}-{model}-{slug}"[:80]


def commit(root: Path, paths: list[Path], *, subject: str, why: str, basis: str, trailers: dict[str, str],
           sync: bool, removed: list[Path] | None = None) -> str:
    """Stage the given paths and commit. Returns the commit sha. Caller must hold `lock()`."""
    body = f"{subject}\n\nWhy: {why}\nBasis: {basis}\n\n" + "\n".join(f"{k}: {v}" for k, v in trailers.items())
    for p in paths:
        git(root, "add", "--", str(p))
    for p in removed or []:
        git(root, "rm", "-q", "--cached", "--ignore-unmatch", "--", str(p))
    if not git(root, "diff", "--cached", "--name-only").strip():
        raise Conflict("Nothing changed.")
    git(root, "commit", "-q", "-m", body)
    sha = git(root, "rev-parse", "HEAD").strip()
    if sync:
        push(root)
    return sha


def pull(root: Path) -> None:
    git(root, "pull", "--rebase", "-q")


def push(root: Path) -> None:
    # WRITING.md: never force-push. A rejected push means someone else wrote first.
    r = subprocess.run(["git", "push", "-q"], cwd=root, capture_output=True, text=True)
    if r.returncode != 0:
        pull(root)
        git(root, "push", "-q")


def lock():
    return _lock


def history(root: Path, limit: int = 50, path: str | None = None) -> list[dict]:
    sep, end = "\x1f", "\x1e"
    args = ["log", f"-n{limit}", f"--format=%H{sep}%an{sep}%aI{sep}%s{sep}%b{end}"]
    if path:
        args += ["--", path]
    out = git(root, *args, check=False)
    entries = []
    for rec in out.split(end):
        rec = rec.strip("\n")
        if not rec:
            continue
        sha, author, date, subject, body = (rec.split(sep) + [""] * 5)[:5]
        trailers = dict(re.findall(r"^(RB-[\w-]+):\s*(.+)$", body, re.M))
        why = re.search(r"^Why:\s*(.+)$", body, re.M)
        files = [f for f in git(root, "show", "--name-only", "--format=", sha, check=False).splitlines() if f]
        entries.append({
            "sha": sha, "author": author, "date": date, "subject": subject,
            "why": why.group(1) if why else None, "trailers": trailers, "files": files,
        })
    return entries


def revert_change(root: Path, change: str, *, reason: str, model: str, sync: bool) -> str:
    """WRITING.md "Undoing a change": revert every commit with this RB-Change id, newest first, in one commit."""
    shas = git(root, "log", "--format=%H", f"--grep=^RB-Change: {re.escape(change)}$").split()
    if not shas:
        raise Conflict(f"No commits carry RB-Change: {change}.")
    r = subprocess.run(["git", "revert", "--no-commit", *shas], cwd=root, capture_output=True, text=True)
    if r.returncode != 0:
        git(root, "revert", "--abort", check=False)
        raise Conflict(f"Undo conflicts with a later change; nothing was changed. ({r.stderr.strip()[:300]})")
    body = (
        f"revert: undo {change}\n\nWhy: {reason or 'the owner asked to undo it'}\n"
        f"Basis: owner request in the Jarvis app, {dt.date.today()}\n\n"
        f"RB-Change: {change_id(model, 'undo-' + change[-30:])}\nRB-Model: {model}\nRB-Type: revert\n"
        f"RB-Tier: act\nRB-Basis: verbatim\nRB-Auth: approved\nRB-Reverts: {change}\nRB-By: owner"
    )
    git(root, "commit", "-q", "-m", body)
    sha = git(root, "rev-parse", "HEAD").strip()
    if sync:
        push(root)
    return sha
