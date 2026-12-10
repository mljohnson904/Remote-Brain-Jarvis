#!/usr/bin/env python3
"""Write reports/changes/YYYY-MM-DD.md: every logged change, from commit trailers.

Reports only. It never changes memory or proposals. See WRITING.md, "The daily change log".
Run from the repo root:  python3 scripts/build_changelog.py [days-to-rebuild]
Needs full history (CI checks out with fetch-depth: 0).
"""
import collections
import datetime
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "reports" / "changes"
APPROVED = ("memory/", "active/", "work/")
AUTONOMY_START = "2000-01-01"  # earliest date to report on
SEP, END = "\x1f", "\x1e"
ON = re.compile(r"^\*\*Autonomy: on\.\*\*\s*$", re.M)  # the switch line only
PAUSED = re.compile(r"^\*\*Autonomy: paused\.\*\*\s*$", re.M)
AUTH = ("autonomous", "approved", "proposal")  # RB-Auth values; missing counts as autonomous


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def trailers(body):
    return {k: v.strip() for k, v in re.findall(r"^(RB-[A-Za-z]+):\s*(.+)$", body, re.M)}


def field(body, name):
    m = re.search(rf"^{name}:\s*(.+(?:\n(?!\w[\w-]*:).+)*)", body, re.M)
    return " ".join(m.group(1).split()) if m else ""


DECLARATION = re.compile(r"^\W*autonomy\W*:", re.I | re.M)  # any line that looks like the switch


def switch(text):
    """Fail closed: on only if there is exactly one switch line and it is exactly `**Autonomy: on.**`."""
    if len(DECLARATION.findall(text)) != 1:
        return "unknown (treated as paused)"
    if ON.search(text):
        return "on"
    if PAUSED.search(text):
        return "paused"
    return "unknown (treated as paused)"


def paused_at(sha):
    """True unless PROTOCOL.md clearly said `Autonomy: on` as of this commit's parent."""
    try:
        text = git("show", f"{sha}^:PROTOCOL.md")
    except subprocess.CalledProcessError:
        return True
    return switch(text) != "on"


def autonomy_status():
    text = (ROOT / "PROTOCOL.md").read_text() if (ROOT / "PROTOCOL.md").exists() else ""
    return switch(text)


def commits(since=AUTONOMY_START):
    """All commits since `since`, oldest first, with trailers and touched files."""
    log = git("log", "--reverse", f"--since={since}T00:00:00", "--name-only",
              f"--format={END}%H{SEP}%P{SEP}%cI{SEP}%B{SEP}")
    out = []
    for chunk in log.split(END)[1:]:
        sha, parents, date, body, files = chunk.split(SEP, 4)
        out.append({"sha": sha, "root": not parents.strip(), "date": date[:10], "body": body.strip(), "rb": trailers(body),
                    "subject": body.strip().splitlines()[0] if body.strip() else "",
                    "files": [f for f in files.split("\n") if f.strip()]})
    return out


def changes(all_commits):
    """Group commits by RB-Change id. Returns (changes by id, unlogged commits)."""
    grouped, unlogged = collections.OrderedDict(), []
    for c in all_commits:
        cid = c["rb"].get("RB-Change")
        if not cid:
            # A repository's first commit (e.g. "Use this template") is setup, not a memory change.
            if not c["root"] and any(f.startswith(APPROVED) for f in c["files"]):
                unlogged.append(c)
            continue
        grouped.setdefault(cid, []).append(c)
    result = {}
    for cid, cs in grouped.items():
        first = cs[0]
        result[cid] = {
            "id": cid, "date": first["date"], "commits": [c["sha"][:7] for c in cs],
            "subject": first["subject"], "model": first["rb"].get("RB-Model", "?"),
            "type": first["rb"].get("RB-Type", "?"), "tier": first["rb"].get("RB-Tier", "act"),
            "why": field(first["body"], "Why"), "basis": field(first["body"], "Basis"),
            "files": sorted({f for c in cs for f in c["files"]}),
            "reverts": first["rb"].get("RB-Reverts"), "corrects": first["rb"].get("RB-Corrects"),
            "by": first["rb"].get("RB-By"),
            "sensitive": first["rb"].get("RB-Sensitive", "").lower() == "yes",
            "basis_kind": first["rb"].get("RB-Basis", "?"),
            "auth": first["rb"].get("RB-Auth", "autonomous").lower(),
            "while_paused": first["rb"].get("RB-Auth", "autonomous").lower() == "autonomous"
                            and any(f.startswith(APPROVED) for c in cs for f in c["files"])
                            and any(paused_at(c["sha"]) for c in cs)
                            and first["rb"].get("RB-Type") not in ("governance", "revert"),
        }
    # Mark changes that were later undone or corrected, and by whom.
    for ch in result.values():
        for key, verb in (("reverts", "undone"), ("corrects", "corrected")):
            target = result.get(ch[key] or "")
            if target:
                target.setdefault("fate", []).append(f"{verb} by {ch['by'] or '?'} in `{ch['id']}`")
    return result, unlogged


def overlaps(day_changes):
    """Changes by different models to the same approved file on the same day: audit these."""
    by_file = collections.defaultdict(set)
    for c in day_changes:
        for f in c["files"]:
            if f.startswith(APPROVED):
                by_file[f].add((c["model"], c["id"]))
    return {f: sorted(v) for f, v in by_file.items() if len({m for m, _ in v}) > 1}


def area(files):
    for a in APPROVED:
        if any(f.startswith(a) for f in files):
            return a
    return "other"


def entry(ch):
    lines = [f"- **{ch['subject']}** · `{ch['id']}` · {ch['model']} · {ch['type']} · {ch['auth']}"]
    if ch["sensitive"]:
        # Sensitive: don't copy the reasoning or the owner's words into another file. The commit has them.
        lines.append("  - Sensitive: details are in the commit and the file, not repeated here")
    else:
        lines += [f"  - Why: {ch['why'] or '_(missing)_'}",
                  f"  - Basis ({ch['basis_kind']}): {ch['basis'] or '_(missing)_'}"]
    lines += [f"  - Files: " + ", ".join(f"`{f}`" for f in ch["files"]),
              f"  - Commits: " + ", ".join(f"`{s}`" for s in ch["commits"])]
    if ch.get("fate"):
        lines.append("  - Later: " + "; ".join(ch["fate"]))
    elif ch["type"] not in ("revert", "governance"):
        lines.append(f"  - To undo: tell either model \"undo {ch['id']}\"")
    return lines


def open_proposals():
    return sorted(p.name for p in (ROOT / "proposals").glob("*.md") if p.name != "README.md")


def write_day(day, day_changes, day_unlogged):
    flag = [c for c in day_changes if c["tier"] == "flag" and c["type"] != "revert"]
    undo = [c for c in day_changes if c["type"] == "revert" or c["corrects"]]
    paused = [c for c in day_changes if c["while_paused"]]
    missing = [c for c in day_changes if c["type"] not in ("revert", "governance")
               and c["auth"] != "proposal" and not c["sensitive"] and (not c["basis"] or c["basis_kind"] not in ("verbatim", "endorsed"))]
    overlap = overlaps(day_changes)
    routine = [c for c in day_changes if c not in flag + undo + paused + missing]
    proposals = open_proposals()

    exceptions = []
    exceptions += [f"- **Unlogged commit** `{c['sha'][:7]}` ({c['subject']}): " + ", ".join(
        f"`{f}`" for f in c["files"]) for c in day_unlogged]
    exceptions += [f"- **Autonomous change while autonomy was off:** `{c['id']}` ({c['model']})" for c in paused]
    exceptions += [f"- **Unknown RB-Auth value:** `{c['id']}` ({c['auth']})" for c in day_changes if c["auth"] not in AUTH]
    exceptions += [f"- **Same file, two models:** `{f}`: " + ", ".join(f"`{i}`" for _, i in v)
                   + ". Check neither overwrote the other." for f, v in sorted(overlap.items())]
    exceptions += [f"- **Missing or unmarked basis:** `{c['id']}` ({c['model']})" for c in missing]

    types = collections.Counter(c["type"] for c in routine)
    out = [f"# Changes — {day}", "",
           f"Autonomy: **{autonomy_status()}** · {len(day_changes)} change(s) · "
           f"{len(proposals)} open proposal(s)", ""]
    if not (exceptions or flag or undo):
        out += ["**Nothing new needs you.**", ""]
    if exceptions:
        out += [f"## Needs a look ({len(exceptions)})", ""] + exceptions + [""]
    if flag:
        out += [f"## Flagged changes ({len(flag)})", ""] + [l for c in flag for l in entry(c)] + [""]
    if undo:
        out += [f"## Undone or corrected ({len(undo)})", ""] + [l for c in undo for l in entry(c)] + [""]
    if proposals:
        out += [f"## Waiting on your decision ({len(proposals)})", ""]
        out += [f"- `proposals/{n}`" for n in proposals] + [""]
    out += [f"## Routine ({len(routine)})", ""]
    if routine:
        out += ["Summary: " + ", ".join(f"{n} {t}" for t, n in types.most_common()), "",
                "<details><summary>Details</summary>", ""]
        out += [l for c in routine for l in entry(c)] + ["", "</details>"]
    else:
        out.append("- None.")
    out += ["", "_Generated by `scripts/build_changelog.py` from commit trailers. Reports only._"]
    path = OUT / f"{day}.md"
    text = "\n".join(out) + "\n"
    if not path.exists() or path.read_text() != text:
        OUT.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return True
    return False


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 14
    today = datetime.date.today()
    start = max(datetime.date.fromisoformat(AUTONOMY_START), today - datetime.timedelta(days=days))
    all_changes, unlogged = changes(commits())
    written = 0
    for i in range((today - start).days + 1):
        day = (start + datetime.timedelta(days=i)).isoformat()
        dc = [c for c in all_changes.values() if c["date"] == day]
        du = [c for c in unlogged if c["date"] == day]
        if dc or du:
            written += write_day(day, dc, du)
    print(f"Change log: {len(all_changes)} changes, {len(unlogged)} unlogged, {written} day file(s) updated")


def measurement(today, window):
    """Counts for the weekly digest: autonomous changes and how many were undone/corrected."""
    since = (today - datetime.timedelta(days=window)).isoformat()
    all_changes, unlogged = changes(commits(max(since, AUTONOMY_START)))
    auto = [c for c in all_changes.values() if c["type"] not in ("revert", "governance") and not c["corrects"]
            and c["auth"] == "autonomous"]
    rows = collections.defaultdict(lambda: [0, 0, 0])  # changes, by owner, by audit
    for c in auto:
        by_owner = any("by owner" in f for f in c.get("fate", []))
        audit = any("by audit" in f for f in c.get("fate", []))
        for key in (f"tier: {c['tier']}", f"type: {c['type']}", f"area: {area(c['files'])}", f"model: {c['model']}",
                    f"basis: {c['basis_kind']}"):
            rows[key][0] += 1
            rows[key][1] += by_owner
            rows[key][2] += audit
    return len(auto), dict(sorted(rows.items())), len(unlogged)


if __name__ == "__main__":
    main()
