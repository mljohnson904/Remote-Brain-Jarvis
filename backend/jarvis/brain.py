"""Read and write the Remote Brain files, following PROTOCOL.md and WRITING.md."""
from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import re
from dataclasses import dataclass, field
from pathlib import Path

AUTONOMY_ON = "**Autonomy: on.**"
AUTONOMY_PAUSED = "**Autonomy: paused.**"

# Folders the API lists and reads. Everything else (scripts, .github, tests, examples) stays out.
READABLE_ROOT_FILES = ("PROTOCOL.md", "WRITING.md", "README.md", "INDEX.md")
READABLE_DIRS = ("memory", "active", "work", "proposals", "research", "archive", "reports", "exports", "instructions", "agents")
# Targets a proposal may change once the owner approves it.
APPROVED_DIRS = ("memory", "active", "work", "archive", "research")
GOVERNANCE_FILES = ("PROTOCOL.md", "WRITING.md")
GOVERNANCE_DIRS = ("instructions",)
PROPOSAL_TYPES = ("add", "correct", "remove", "archive", "governance")
WHY_OWNER = ("interpretation", "contradiction", "research promotion", "major decision", "governance", "unsure")

FM_RE = re.compile(r"\A---\n(.*?)\n---\n?", re.S)
CONTENT_RE = re.compile(r"## Proposed content\n+````markdown\n(.*?)\n````", re.S)


class BrainError(Exception):
    status = 400


class NotFound(BrainError):
    status = 404


class Forbidden(BrainError):
    status = 403


class Conflict(BrainError):
    status = 409


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    m = FM_RE.match(text)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "#")):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.split("#", 1)[0].strip() if k.strip() == "review_by" else v.strip()
    return meta, text[m.end():]


def sha(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:50] or "change"


def today() -> str:
    return dt.date.today().isoformat()


@dataclass
class Proposal:
    id: str
    path: str
    type: str
    target: str
    source: str
    created: str
    why_owner: str
    question: str
    change: str
    basis: str
    proposed_content: str | None
    sha: str
    raw: str = field(repr=False)

    def summary(self) -> dict:
        d = self.__dict__.copy()
        d.pop("raw")
        return d


class Brain:
    def __init__(self, root: Path):
        self.root = root.resolve()

    # ---------- paths ----------
    def resolve(self, rel: str) -> Path:
        rel = rel.strip().lstrip("/")
        p = (self.root / rel).resolve()
        if self.root not in p.parents and p != self.root:
            raise Forbidden("Path is outside the brain.")
        return p

    def rel(self, p: Path) -> str:
        return p.relative_to(self.root).as_posix()

    def is_readable(self, rel: str) -> bool:
        parts = rel.split("/")
        if len(parts) == 1:
            return rel in READABLE_ROOT_FILES
        return parts[0] in READABLE_DIRS

    def is_governance(self, rel: str) -> bool:
        return rel in GOVERNANCE_FILES or rel.split("/")[0] in GOVERNANCE_DIRS

    def check_target(self, rel: str, ptype: str) -> None:
        if not rel.endswith(".md"):
            raise BrainError("Targets must be Markdown files.")
        self.resolve(rel)
        if self.is_governance(rel):
            if ptype != "governance":
                raise Forbidden("Governance files can only change through a proposal of type 'governance'.")
            return
        if rel.split("/")[0] not in APPROVED_DIRS or "/" not in rel:
            raise Forbidden(f"Proposals may target only {', '.join(APPROVED_DIRS)} or governance files.")

    # ---------- reading ----------
    def read(self, rel: str) -> dict:
        if not self.is_readable(rel):
            raise Forbidden("That file isn't served by the API.")
        p = self.resolve(rel)
        if not p.is_file():
            raise NotFound(f"No file at {rel}.")
        text = p.read_text(errors="replace")
        meta, body = parse_frontmatter(text)
        return {"path": rel, "frontmatter": meta, "body": body, "content": text, "sha": sha(text)}

    def list_files(self, folder: str | None = None) -> list[dict]:
        out = []
        dirs = [folder] if folder else list(READABLE_DIRS)
        if folder and folder not in READABLE_DIRS:
            raise Forbidden(f"Folder must be one of: {', '.join(READABLE_DIRS)}.")
        if not folder:
            for name in READABLE_ROOT_FILES:
                if (self.root / name).is_file():
                    out.append(self._entry(self.root / name))
        for d in dirs:
            base = self.root / d
            if base.is_dir():
                out.extend(self._entry(p) for p in sorted(base.rglob("*.md")))
        return out

    def _entry(self, p: Path) -> dict:
        text = p.read_text(errors="replace")
        meta, body = parse_frontmatter(text)
        rel = self.rel(p)
        return {
            "path": rel,
            "folder": rel.split("/")[0] if "/" in rel else "",
            "name": meta.get("name") or p.stem,
            "description": meta.get("description", ""),
            "updated": meta.get("updated"),
            "review_by": meta.get("review_by"),
            "approved": rel.split("/")[0] in ("memory", "active", "work"),
            "size": len(text),
        }

    # ---------- autonomy ----------
    def autonomy(self) -> str:
        p = self.root / "PROTOCOL.md"
        if not p.is_file():
            return "paused"
        lines = [ln.strip() for ln in p.read_text().splitlines() if ln.strip().startswith("**Autonomy:")]
        # Fail closed (PROTOCOL.md): anything but exactly one "on" line means paused.
        return "on" if lines == [AUTONOMY_ON] else "paused"

    def set_autonomy(self, state: str) -> Path:
        p = self.root / "PROTOCOL.md"
        text = p.read_text()
        lines = [ln for ln in text.splitlines() if ln.strip().startswith("**Autonomy:")]
        if len(lines) != 1:
            raise Conflict("PROTOCOL.md must contain exactly one autonomy line.")
        new = AUTONOMY_ON if state == "on" else AUTONOMY_PAUSED
        p.write_text(text.replace(lines[0], new, 1))
        return p

    # ---------- proposals ----------
    def list_proposals(self) -> list[Proposal]:
        d = self.root / "proposals"
        if not d.is_dir():
            return []
        return [self._parse_proposal(p) for p in sorted(d.glob("*.md")) if p.name != "README.md"]

    def get_proposal(self, pid: str) -> Proposal:
        if not re.fullmatch(r"[A-Za-z0-9._-]+", pid):
            raise BrainError("Invalid proposal id.")
        p = self.root / "proposals" / f"{pid}.md"
        if not p.is_file():
            raise NotFound(f"No proposal {pid}.")
        return self._parse_proposal(p)

    def _parse_proposal(self, p: Path) -> Proposal:
        text = p.read_text(errors="replace")
        meta, body = parse_frontmatter(text)
        sections = dict(re.findall(r"^## (\w[\w ]*)\n(.*?)(?=^## |\Z)", body, re.S | re.M))
        m = CONTENT_RE.search(body)
        return Proposal(
            id=p.stem, path=self.rel(p), type=meta.get("type", ""), target=meta.get("target", ""),
            source=meta.get("source", ""), created=meta.get("created", ""), why_owner=meta.get("why_owner", ""),
            question=sections.get("Question", "").strip(), change=sections.get("Change", "").strip(),
            basis=sections.get("Basis", "").strip(), proposed_content=m.group(1) + "\n" if m else None,
            sha=sha(text), raw=text,
        )

    def write_proposal(self, *, type: str, target: str, source: str, why_owner: str, question: str,
                       change: str, basis: str, proposed_content: str | None, slug: str | None) -> Path:
        if type not in PROPOSAL_TYPES:
            raise BrainError(f"type must be one of {PROPOSAL_TYPES}.")
        if why_owner not in WHY_OWNER:
            raise BrainError(f"why_owner must be one of {WHY_OWNER}.")
        if not re.fullmatch(r"[a-z0-9-]{1,30}", source):
            raise BrainError("source must be a short lowercase name, e.g. claude, chatgpt, jarvis.")
        self.check_target(target, type)
        name = f"{today()}-{source}-{slugify(slug or question)}"
        p = self.root / "proposals" / f"{name}.md"
        n = 2
        while p.exists():
            p = self.root / "proposals" / f"{name}-{n}.md"
            n += 1
        text = (
            f"---\ntype: {type}\ntarget: {target}\nsource: {source}\ncreated: {today()}\nwhy_owner: {why_owner}\n---\n\n"
            f"## Question\n{question.strip()}\n\n## Change\n{change.strip()}\n\n## Basis\n{basis.strip()}\n"
        )
        if proposed_content is not None:
            if "````" in proposed_content:
                raise BrainError("proposed_content can't contain a ```` fence.")
            text += f"\n## Proposed content\n\n````markdown\n{proposed_content.rstrip()}\n````\n"
        p.parent.mkdir(exist_ok=True)
        p.write_text(text)
        return p

    def write_target(self, rel: str, content: str) -> Path:
        p = self.resolve(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content if content.endswith("\n") else content + "\n")
        return p

    def record_decision(self, project: str, line: str) -> Path:
        """Add a line to active/decisions.md, newest first, below the frontmatter and comment."""
        p = self.root / "active" / "decisions.md"
        text = p.read_text() if p.is_file() else "---\nname: decisions\ndescription: Decisions the owner has made.\nupdated: \n---\n"
        entry = f"- {today()} · {project or 'general'} · {line.strip()}"
        m = FM_RE.match(text)
        head, body = (text[: m.end()], text[m.end():]) if m else ("", text)
        head = re.sub(r"^updated:.*$", f"updated: {today()}", head, count=1, flags=re.M)
        comment = re.match(r"\s*<!--.*?-->\n?", body, re.S)
        lead, rest = (body[: comment.end()], body[comment.end():]) if comment else ("\n", body)
        p.write_text(head + lead + entry + "\n" + rest.lstrip("\n"))
        return p


# ---------- sensitive-data check (reuses scripts/check_sensitive.py) ----------
def sensitive_findings(root: Path, text: str) -> tuple[list[str], list[str]]:
    script = root / "scripts" / "check_sensitive.py"
    if not script.is_file():
        return [], []
    spec = importlib.util.spec_from_file_location("check_sensitive", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    blocks, warns = [], []
    for n, line in enumerate(text.splitlines(), 1):
        if mod.IGNORE in line:
            continue
        blocks += [f"line {n}: {name}" for name, pat in mod.BLOCK if re.search(pat, line)]
        for m in mod.CARD.finditer(line):
            digits = re.sub(r"\D", "", m.group())
            if 13 <= len(digits) <= 19 and mod.luhn(digits):
                blocks.append(f"line {n}: possible card number")
        warns += [f"line {n}: {name}" for name, pat in mod.WARN if re.search(pat, line)]
    return blocks, warns
