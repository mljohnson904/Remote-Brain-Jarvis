#!/usr/bin/env python3
"""Look for credentials and likely customer data before (or after) they land in Git.

PROTOCOL.md: never store credentials or other people's confidential data. This is a backstop for
that rule, not a replacement: it catches known formats, not everything.

  python3 scripts/check_sensitive.py            # every tracked file (CI)
  python3 scripts/check_sensitive.py --staged   # staged changes only (pre-commit hook)

Exit 1 on any BLOCK finding. WARN findings print but don't fail.
To allow a known-safe line, add the text `sensitive-check: ignore` to that line.
"""
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
IGNORE = "sensitive-check: ignore"
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".zip", ".ico", ".woff", ".woff2"}

BLOCK = [
    ("private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("GitHub token", r"\b(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b"),
    ("Anthropic key", r"\bsk-ant-[A-Za-z0-9_\-]{20,}"),
    ("OpenAI key", r"\bsk-(proj-)?[A-Za-z0-9_\-]{32,}"),
    ("AWS access key", r"\b(AKIA|ASIA)[A-Z0-9]{16}\b"),
    ("Google API key", r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    ("Slack token", r"\bxox[abposr]-[A-Za-z0-9\-]{10,}"),
    ("Discord bot token", r"\b[MNO][A-Za-z\d_\-]{23,27}\.[A-Za-z\d_\-]{6}\.[A-Za-z\d_\-]{27,40}\b"),
    ("Social Security number", r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b"),
    ("credential assignment",
     r"(?i)\b(password|passwd|api[_-]?key|secret|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*"
     r"['\"]?(?!<|\$\{|your|example|xxx|\*\*\*|none|null|true|false)[^\s'\"]{8,}"),
]
WARN = [
    ("phone number (customer data?)", r"(?<!\d)(\+?1[\s.\-]?)?\(?\d{3}\)?[\s.\-]\d{3}[\s.\-]\d{4}(?!\d)"),
    ("email address (customer data?)", r"\b[\w.+\-]+@(?!example\.|anthropic\.com|users\.noreply)[\w\-]+\.[\w.\-]+\b"),
]
CARD = re.compile(r"(?<!\d)(?:\d[ \-]?){13,19}(?!\d)")


def luhn(digits):
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def targets(staged):
    """(path, [(line_no, text)]) for each file to check."""
    if not staged:
        for rel in git("ls-files").splitlines():
            p = ROOT / rel
            if p.suffix.lower() in SKIP_SUFFIXES or not p.is_file():
                continue
            yield rel, list(enumerate(p.read_text(errors="replace").splitlines(), 1))
        return
    # Staged mode: only the added lines, so old history doesn't block new commits.
    diff = git("diff", "--cached", "--unified=0", "--no-color", "--diff-filter=AM")
    rel, lines, line_no = None, [], 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            if rel and lines:
                yield rel, lines
            rel, lines = line[6:] if line.startswith("+++ b/") else None, []
        elif line.startswith("@@"):
            line_no = int(re.search(r"\+(\d+)", line).group(1))
        elif line.startswith("+") and rel:
            if pathlib.Path(rel).suffix.lower() not in SKIP_SUFFIXES:
                lines.append((line_no, line[1:]))
            line_no += 1
    if rel and lines:
        yield rel, lines


def scan(staged=False):
    blocks, warns = [], []
    for rel, lines in targets(staged):
        if rel == "scripts/check_sensitive.py":
            continue
        for n, text in lines:
            if IGNORE in text:
                continue
            for name, pat in BLOCK:
                if re.search(pat, text):
                    blocks.append(f"{rel}:{n}: {name}")
            for m in CARD.finditer(text):
                digits = re.sub(r"\D", "", m.group())
                if 13 <= len(digits) <= 19 and luhn(digits):
                    blocks.append(f"{rel}:{n}: possible card number")
            for name, pat in WARN:
                if re.search(pat, text):
                    warns.append(f"{rel}:{n}: {name}")
    return blocks, warns


def main():
    blocks, warns = scan("--staged" in sys.argv)
    # Findings name the file, line and kind only; never echo the matched value.
    for w in warns:
        print(f"WARN  {w}")
    for b in blocks:
        print(f"BLOCK {b}")
    if blocks:
        print(f"\n{len(blocks)} blocking finding(s). Remove the value (and tell the owner), or mark a "
              f"known-safe line with `{IGNORE}`.")
        sys.exit(1)
    print(f"No blocking findings ({len(warns)} warning(s)).")


if __name__ == "__main__":
    main()
