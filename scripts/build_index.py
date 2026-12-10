#!/usr/bin/env python3
"""Generate INDEX.md from the repo itself, so nobody maintains it by hand.

Descriptions come from each file's frontmatter `description:` (plus `review_by:` if set).
Files without frontmatter use the fixed descriptions below, or their first text line.
Run from the repo root:  python3 scripts/build_index.py
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "INDEX.md"

FIXED = {
    "PROTOCOL.md": "Core rules for models: when to read, when to write, conflicts, what never goes in",
    "WRITING.md": "How to write: curation, size targets, tiers, commit format, undo, logs, proposals (read before writing)",
    "README.md": "What this repo is and how it's laid out",
    "exports/remote-brain-export.md": "All approved files combined into one, for models that can't reach GitHub (auto-built)",
    "reports/weekly-digest.md": "Weekly review digest: pending proposals, files past their review date (auto-built)",
    "proposals/README.md": "How pending proposals work; any other file in `proposals/` is unapproved",
}

SECTIONS = [
    ("Start here", lambda p: p in ("PROTOCOL.md", "README.md")),
    ("Approved: who the owner is (`memory/`)", lambda p: p.startswith("memory/")),
    ("Approved: what's in motion (`active/`)", lambda p: p.startswith("active/")),
    ("Approved: work (`work/`)", lambda p: p.startswith("work/")),
    ("Not approved: evidence and pending changes", lambda p: p.startswith(("research/", "proposals/"))),
    ("Setup and tools", lambda p: p.startswith(("instructions/", "exports/", "reports/", "scripts/"))),
]
SKIP = ("tests/", "archive/", ".github/", "examples/")


def describe(path):
    text = (ROOT / path).read_text(errors="replace")
    fm = re.match(r"---\n(.*?)\n---", text, re.S)
    desc = review = None
    if fm:
        d = re.search(r"^description:\s*(.+)$", fm.group(1), re.M)
        r = re.search(r"^review_by:\s*(\S+)", fm.group(1), re.M)
        desc = d.group(1).strip() if d else None
        review = r.group(1) if r else None
    desc = desc or FIXED.get(path)
    if not desc:
        for line in text.splitlines():
            line = line.strip().lstrip("#").strip()
            if line and not line.startswith(("---", "|")):
                desc = line
                break
    desc = (desc or "").replace("|", "/")
    return desc + (f" (review by {review})" if review else "")


def main():
    files = sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.md"))
    files = [p for p in files if not p.startswith(SKIP) and p != "INDEX.md"]
    files = [p for p in files if not (p.startswith("proposals/") and p != "proposals/README.md")]
    scripts = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "scripts").glob("*.py"))

    out = [
        "# INDEX",
        "",
        "Every file in Remote Brain, by exact path. **Read this first**, then open files by path.",
        "Don't use search; GitHub doesn't index this repo.",
        "",
        "_Generated automatically by `scripts/build_index.py` on every change. Don't edit by hand._",
    ]
    for title, match in SECTIONS:
        rows = [p for p in files + scripts if match(p)]
        if not rows:
            continue
        out += ["", f"## {title}", "", "| Path | What's in it |", "|---|---|"]
        for p in rows:
            desc = describe(p) if p.endswith(".md") else "Maintenance script"
            out.append(f"| `{p}` | {desc} |")
    out += ["", "`tests/` (synthetic, never memory) and `archive/` (history only) are not listed.",
            "Pending proposals are listed in `reports/weekly-digest.md`, not here.", ""]
    text = "\n".join(out)
    if OUT.exists() and OUT.read_text() == text:
        print("INDEX unchanged.")
        return
    OUT.write_text(text)
    print(f"Wrote INDEX.md: {sum(1 for l in out if l.startswith('| `'))} files")


if __name__ == "__main__":
    main()
