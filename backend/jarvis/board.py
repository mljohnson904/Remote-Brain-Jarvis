"""agents/HANDOFF.md as the store for /api/v1 handoffs.

The agents already read this board at the start of every session and mark entries done when they finish
(agents/README.md). Using it as the source means a handoff made in the dashboard reaches the other agent with
no extra step, and an agent closing an entry shows up in the dashboard as completed.

Entry format (newest first, below the `---` line):

    ## 2026-12-10 · codex → claude · open · remote-brain-jarvis
    **Title.**
    Summary paragraph.
    - Next: the next action
    - Ref: path, PR or commit
    - 2026-12-10 · reply from claude: ...

The project id after the status is optional. Entries agents write by hand without the bold title, Next or
Ref lines still parse: the first sentence becomes the title.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

BOARD = "agents/HANDOFF.md"
HEAD_RE = re.compile(r"^## (\d{4}-\d{2}-\d{2}) · (\w+) → (\w+) · (open|done|complete)(?: · ([\w.-]+))?\s*$")
REPLY_RE = re.compile(r"^- \d{4}-\d{2}-\d{2} · reply from ")


def _entries(lines: list[str]) -> list[tuple[int, int]]:
    """(start, end) line ranges of each entry, skipping fenced code (the format example)."""
    starts, fence = [], False
    for i, ln in enumerate(lines):
        if ln.startswith("```"):
            fence = not fence
        elif not fence and HEAD_RE.match(ln):
            starts.append(i)
    out = []
    for n, s in enumerate(starts):
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        out.append((s, end))
    return out


def entry_id(date: str, frm: str, to: str, first_line: str) -> str:
    return hashlib.sha1(f"{date}|{frm}|{to}|{first_line.strip()}".encode()).hexdigest()[:12]


def parse(root: Path, default_project: str = "") -> list[dict]:
    p = root / BOARD
    if not p.is_file():
        return []
    lines = p.read_text().splitlines()
    out = []
    for s, e in _entries(lines):
        date, frm, to, status, project = HEAD_RE.match(lines[s]).groups()
        if frm not in ("codex", "claude") or to not in ("codex", "claude"):
            continue
        body = [ln for ln in lines[s + 1:e] if ln.strip() and ln.strip() != "---"]
        first = body[0] if body else ""
        title_m = re.match(r"^\*\*(.+?)\*\*\s*$", first)
        text_lines = body[1:] if title_m else body
        nxt = ref = ""
        bullets, prose, replies = [], [], []
        for ln in text_lines:
            if ln.startswith("- Next:"):
                nxt = ln[7:].strip()
            elif ln.startswith("- Ref:"):
                ref = ln[6:].strip()
            elif REPLY_RE.match(ln):
                replies.append(ln[2:].strip())
            elif ln.lstrip().startswith("- "):
                bullets.append(ln.strip()[2:])
            else:
                prose.append(ln.strip())
        summary = " ".join(prose).strip()
        if title_m:
            title = title_m.group(1).rstrip(".")
        else:
            title = re.split(r"(?<=[.:])\s", summary, maxsplit=1)[0].rstrip(".:") if summary else "Handoff"
            if len(title) > 80:  # a hand-written entry's first sentence can be long
                title = title[:80].rsplit(" ", 1)[0].rstrip(",;:(`") + "…"
        if bullets:
            summary = (summary + "\n" + "\n".join(f"- {b}" for b in bullets)).strip()
        if replies:
            summary = (summary + "\n\n" + "\n".join(replies)).strip()
        out.append({
            "id": entry_id(date, frm, to, first),
            "projectId": project or default_project,
            "title": title[:120], "from": frm, "to": to,
            "summary": summary or title, "nextAction": nxt or (bullets[0] if bullets else ""),
            "reference": ref or BOARD,
            "status": "open" if status == "open" else "complete",
            "createdAt": f"{date}T00:00:00+00:00",
        })
    return out


def add(root: Path, *, date: str, frm: str, to: str, project: str, title: str, summary: str,
        next_action: str, reference: str) -> str:
    p = root / BOARD
    text = p.read_text() if p.is_file() else "# Handoff board\n\n---\n"
    one = lambda s: " ".join(s.split())  # noqa: E731  (single line)
    first = f"**{one(title).rstrip('.')}.**"
    # A summary line can't start a new entry, a code fence or a reply line of its own.
    body = [(" " + ln if re.match(r"\s*(#|```|---|- \d{4}-|- Next:|- Ref:)", ln) else ln)
            for ln in summary.splitlines() if ln.strip()]
    entry = [f"## {date} · {frm} → {to} · open · {project}", first, *body, f"- Next: {one(next_action)}"]
    if reference:
        entry.append(f"- Ref: {one(reference)}")
    lines = text.splitlines()
    # Newest first: right after the first `---` separator that follows the format example.
    sep = next((i for i, ln in enumerate(lines) if ln.strip() == "---"), len(lines) - 1)
    lines[sep + 1:sep + 1] = ["", *entry]
    p.write_text("\n".join(lines).rstrip("\n") + "\n")
    return entry_id(date, frm, to, first)


def set_status(root: Path, hid: str, status: str) -> bool:
    """Rewrite one entry's heading. Returns False if it already had that status."""
    p = root / BOARD
    lines = p.read_text().splitlines()
    for s, e in _entries(lines):
        date, frm, to, old, project = HEAD_RE.match(lines[s]).groups()
        first = next((ln for ln in lines[s + 1:e] if ln.strip() and ln.strip() != "---"), "")
        if entry_id(date, frm, to, first) != hid:
            continue
        new = "open" if status == "open" else "done"
        if (old == "open") == (new == "open"):
            return False
        lines[s] = f"## {date} · {frm} → {to} · {new}" + (f" · {project}" if project else "")
        p.write_text("\n".join(lines) + "\n")
        return True
    raise KeyError(hid)
