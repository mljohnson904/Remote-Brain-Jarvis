#!/usr/bin/env python3
"""Write reports/weekly-digest.md: what needs the owner's attention this week.

Reports only. It never changes memory, proposals or any other file.
Run from the repo root:  python3 scripts/build_digest.py [YYYY-MM-DD]
"""
import datetime
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "reports" / "weekly-digest.md"
APPROVED = ("memory/", "active/", "work/")
STALE_DAYS = 60  # active/ files not updated in this long get flagged
LABELS = ("would-auto-apply", "needs-owner")  # shadow-mode trial; see PROTOCOL.md
TRIAL_LOG_GLOB = "research/remote-brain/*shadow-mode-trial.md"


def frontmatter(path):
    m = re.match(r"---\n(.*?)\n---", path.read_text(errors="replace"), re.S)
    return dict(re.findall(r"^(\w+):\s*(.+)$", m.group(1), re.M)) if m else {}


def as_date(value):
    try:
        return datetime.date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        return None


def shadow_label(fm):
    """A missing or unknown label counts as needs-owner."""
    label = fm.get("shadow", "").split("#")[0].strip()
    return label if label in LABELS else "needs-owner (unlabeled)"


def trial_rows():
    """Rows of the shadow-mode trial log, as dicts. Header and separator rows are skipped."""
    rows = []
    for log in sorted(ROOT.glob(TRIAL_LOG_GLOB)):
        lines = [l for l in log.read_text().splitlines() if l.startswith("|")]
        if not lines:
            continue
        keys = [c.strip() for c in lines[0].strip("|").split("|")]
        for line in lines[1:]:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if set("".join(cells)) <= set("-: "):
                continue
            rows.append(dict(zip(keys, cells + [""] * (len(keys) - len(cells)))))
    return rows


DECISIONS = ("approved", "edited", "rejected")
OWNER_LABELS = ("", "auto", "owner")


AREAS = ("memory/", "active/", "work/")


def area_of(target):
    return next((a for a in AREAS if target.startswith(a)), "other")


def area_table(valid, against_auto, against_owner):
    """Agreement by target area. An error in memory/ costs more than one in active/."""
    if not valid:
        return []
    out = ["### By area", "",
           "| area | decisions | labeled auto | auto disagreements | needs-owner disagreements | The owner edited or rejected |",
           "|---|---|---|---|---|---|"]
    for area in AREAS + ("other",):
        group = [r for r in valid if area_of(r.get("target", "")) == area]
        if not group:
            continue
        ids = {id(r) for r in group}
        out.append(f"| `{area}` | {len(group)} "
                   f"| {sum(r.get('label') == 'would-auto-apply' for r in group)} "
                   f"| {sum(id(r) in ids for r in against_auto)} "
                   f"| {sum(id(r) in ids for r in against_owner)} "
                   f"| {sum(r.get('decision') != 'approved' for r in group)} |")
    return out + [""]


def trial_section(rows):
    """Compare predicted labels with the owner's decisions. Reports only.

    This measures disagreement with the owner, not the true error rate: a change the owner approved
    unchanged may still have been wrongly labeled. Malformed rows are listed, never counted
    as agreement.
    """
    out = [f"## Shadow-mode trial ({len(rows)} decisions recorded)", "",
           "_Predictions only. Nothing is applied automatically. These counts show disagreement "
           "with the owner's decisions, not the true error rate._", ""]
    if not rows:
        return out + ["- No decisions recorded yet.", ""]
    against_auto, against_owner, malformed = [], [], []
    for r in rows:
        label, decision, owner = r.get("label", ""), r.get("decision", ""), r.get("owner_label", "")
        commit = r.get("commit", "")
        if (label not in LABELS or decision not in DECISIONS or owner not in OWNER_LABELS
                or not re.fullmatch(r"(inbox@)?[0-9a-f]{7,40}", commit)):
            malformed.append(r)
        elif label == "would-auto-apply" and (decision != "approved" or owner == "owner"):
            against_auto.append(r)
        elif label == "needs-owner" and owner == "auto":
            against_owner.append(r)
    valid = len(rows) - len(malformed)
    predicted_auto = sum(r.get("label") == "would-auto-apply" for r in rows if r not in malformed)
    out += [f"- Labeled would-auto-apply: {predicted_auto} of {valid} valid rows",
            f"- **Auto-label disagreements** (would-auto-apply, but the owner edited, rejected, "
            f"or said `owner`): {len(against_auto)}",
            f"- Needs-owner disagreements (needs-owner, but the owner said `auto`): {len(against_owner)}",
            f"- **Malformed rows** (fix these; not counted above): {len(malformed)}", ""]
    out += area_table([r for r in rows if r not in malformed], against_auto, against_owner)
    for title, group in (("Auto-label disagreements", against_auto),
                         ("Needs-owner disagreements", against_owner),
                         ("Malformed rows", malformed)):
        if group:
            out += [f"### {title}", ""]
            out += [f"- {r.get('reviewed', '?')} `{r.get('proposal', '?')}` → `{r.get('target', '?')}`: "
                    f"label `{r.get('label', '')}` ({r.get('reason', '?')}), "
                    f"decision `{r.get('decision', '')}`, commit `{r.get('commit', '')}`"
                    + (f", the owner said `{r['owner_label']}`" if r.get("owner_label") else "")
                    + (f". {r['note']}" if r.get("note") else "") for r in group]
            out.append("")
    return out


def authority_section(today):
    """Delegated-authority measurement (WRITING.md, "Measuring delegated authority")."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from build_changelog import measurement
    from build_changelog import autonomy_status
    out = ["## Delegated authority", "", f"Autonomy is **{autonomy_status()}**.", "",
           "_Undo rates partly reflect how little the owner has looked, not just accuracy; "
           "see the cross-check rule._", ""]
    tighten, widen = [], []
    for window in (7, 30):
        total, rows, unlogged = measurement(today, window)
        out += [f"### Last {window} days: {total} autonomous change(s), {unlogged} unlogged commit(s)", ""]
        if not rows:
            out += ["- None.", ""]
            continue
        out += ["| group | changes | undone/corrected by the owner | by cross-check |", "|---|---|---|---|"]
        out += [f"| {k} | {n} | {j} ({j / n:.0%}) | {a} |" for k, (n, j, a) in rows.items()]
        out.append("")
        if window == 30:
            tighten = [k for k, (n, j, a) in rows.items() if j >= 2]
            widen = [k for k, (n, j, a) in rows.items() if n >= 15 and j == 0 and a == 0]
    out += ["### Boundary review", "",
            "_Moving a boundary is a governance change: propose it; the owner decides._", ""]
    out += [f"- Consider tightening `{k}` (2+ the owner undos/corrections in 30 days)" for k in tighten]
    out += [f"- Consider widening `{k}` (15+ changes, none undone or corrected)" for k in widen]
    if not (tighten or widen):
        out.append("- Nothing flagged.")
    return out + [""]


def main():
    today = as_date(sys.argv[1]) if len(sys.argv) > 1 else datetime.date.today()
    out = [f"# Weekly digest — {today.isoformat()}", "",
           "_Generated by `scripts/build_digest.py`. Reports only; changes nothing._", ""]

    proposals = sorted(p for p in (ROOT / "proposals").glob("*.md") if p.name != "README.md")
    out += [f"## Pending proposals here ({len(proposals)})", ""]
    for p in proposals:
        fm = frontmatter(p)
        reason = fm.get("shadow_reason", "").split("#")[0].strip()
        out.append(f"- `{p.relative_to(ROOT).as_posix()}` → `{fm.get('target', '?')}` "
                   f"({fm.get('source', '?')}, {fm.get('created', '?')}) · "
                   f"**{shadow_label(fm)}**" + (f": {reason}" if reason else ""))
    if not proposals:
        out.append("- None.")
    by_target = {}
    for p in proposals:
        by_target.setdefault(frontmatter(p).get("target", "?").split("#")[0].strip(), []).append(p.name)
    shared = {t: names for t, names in by_target.items() if len(names) > 1}
    if shared:
        out += ["", f"### Same target, more than one proposal ({len(shared)})", "",
                "_Check these for duplicates or conflicts before approving any of them._", ""]
        out += [f"- `{t}`: " + ", ".join(f"`{n}`" for n in names) for t, names in sorted(shared.items())]
    out += authority_section(today)

    overdue, stale = [], []
    for p in sorted(ROOT.rglob("*.md")):
        rel = p.relative_to(ROOT).as_posix()
        if not rel.startswith(APPROVED):
            continue
        fm = frontmatter(p)
        review = as_date(fm.get("review_by", ""))
        updated = as_date(fm.get("updated", ""))
        if review and review <= today:
            overdue.append(f"- `{rel}`: review by {review} ({(today - review).days} days ago). "
                           "Still accurate? Update it or push the date out.")
        elif rel.startswith("active/") and updated and (today - updated).days > STALE_DAYS:
            stale.append(f"- `{rel}`: not updated since {updated}. Still active, or archive it?")
    out += [f"## Past their review date ({len(overdue)})", ""] + (overdue or ["- None."])
    out += ["", f"## Possibly stale (`active/`, no update in {STALE_DAYS}+ days) ({len(stale)})", ""] + (stale or ["- None."])

    oq = ROOT / "active" / "open-questions.md"
    questions = [l for l in oq.read_text().splitlines() if l.startswith("- ")] if oq.exists() else []
    out += ["", f"## Open questions ({len(questions)})", ""] + (questions or ["- None."]) + [""]

    text = "\n".join(out)
    OUT.parent.mkdir(exist_ok=True)
    old = OUT.read_text() if OUT.exists() else ""
    if old.split("\n", 1)[-1] == text.split("\n", 1)[-1]:
        print("Digest unchanged.")
        return
    OUT.write_text(text)
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(proposals)} proposals, {len(overdue)} overdue, {len(stale)} stale")


if __name__ == "__main__":
    main()
