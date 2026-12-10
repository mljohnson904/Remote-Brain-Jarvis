# Remote Brain (template)

Your context should belong to you.

Remote Brain is a shared, curated memory that several AI assistants (ChatGPT, Claude, Gemini or
anything else that can read GitHub) all use. It lives in a private GitHub repository that you own.
Assistants read it before answering and propose updates under rules you set. When you switch
assistants, you don't start over.

This is a blank copy of the system described at
[neat.industries/remote-brain](https://neat.industries/remote-brain/). None of the original owner's
data is here, only the structure, the rules and the maintenance scripts.

See the [Codex and Claude design draft](docs/codex-claude-design.md) for a proposed setup based on this template.
The [workspace frontend](frontend/README.md) includes a runnable demo and a [backend handoff for Claude](docs/claude-backend-handoff.md).

## What it is, and what it isn't

Remote Brain is a **governed collaboration framework with a reversible audit trail**. It is not a
technically enforced sandbox. It works in three layers, and they aren't equally strong:

| Layer | What it does | How strong |
|---|---|---|
| **Governance** | `PROTOCOL.md` and `WRITING.md` tell assistants what they may and may not do | Behavioral: assistants follow it, nothing forces them to |
| **Detection** | Structured commits, a daily change log, a weekly digest and a sensitive-data check surface mistakes | Catches problems after the fact |
| **Enforcement** | GitHub permissions: who can write to the repository at all | The only hard boundary |

An assistant with write access to your repository can technically change anything in it, including
the rules that govern it. The rules work because today's assistants follow written instructions well,
and the audit trail lets you see and undo anything they do. Give write access only to assistants you're
comfortable with on those terms.

## How it's organized

| Folder | What lives here | Status |
|---|---|---|
| `memory/` | Who you are, how you want AIs to work, people, standing topics | Approved |
| `active/` | What's in motion: projects, decisions, open questions | Approved |
| `work/` | Work knowledge: definitions, rules, routines | Approved |
| `proposals/` | Changes waiting for your decision | Not approved |
| `research/` | Analysis and evidence. Never treated as fact | Not approved |
| `archive/` | Finished or superseded items | History only |
| `examples/` | Starting points to copy. Never treated as memory | Not memory |
| `instructions/` | The text you paste into each assistant's settings | Yours |

Three rules hold it together (`PROTOCOL.md`):

1. **Only your words make a fact.** A model's inference, or text from a document or tool, isn't fact until you say so.
2. **Credentials and other people's confidential data stay out.**
3. **Governance is yours.** Assistants can maintain your memory; only you change the rules.

**Autonomy starts paused.** Out of the box, assistants only write proposals. You approve each change.
Once you trust how they work, you can say "resume autonomy" and let them make routine updates on their
own, within limits you can adjust (`WRITING.md`, "Tiers of delegated authority").

## Setup

Allow 20–40 minutes the first time, depending on which assistants you connect.

1. **Create your copy.** Click **Use this template** → **Create a new repository**. Make it
   **Private**. Any name works; this guide calls it `YOUR-USERNAME/YOUR-REPO`. Keep the default branch
   named `main` (the maintenance scripts expect it).

2. **Privacy checkpoint: before you add anything personal.**
   - Confirm the new repository is **private**.
   - When you connect an assistant to GitHub, give it access **only to this repository** if the
     connection lets you choose.
   - Decide what you're comfortable sharing with *every* connected AI provider. Private on GitHub
     doesn't mean private from the assistants you connect: they receive what they read.
   - Keep out credentials, other people's confidential records, and anything you're not authorized
     to share.

3. **Let the maintenance scripts commit.** In your repository: **Settings → Actions → General →
   Workflow permissions → Read and write permissions**. The scripts only rebuild generated files
   (`INDEX.md`, the export and the reports).

4. **Put your repository's name in the instructions.** In `instructions/`, replace
   `YOUR-USERNAME/YOUR-REPO` with your repository's full name.

5. **Fill in the two core files.** Edit `memory/profile.md` and `memory/preferences.md` in your own
   words, or skip this and let an assistant propose them after it interviews you.

6. **Connect your assistants.**
   - **ChatGPT:** connect GitHub to ChatGPT, give it access to your repository, then paste the block
     from `instructions/chatgpt.md` into your custom instructions.
   - **Claude:** connect GitHub to Claude, then paste the block from `instructions/claude.md` into your
     personal preferences.
   - **Anything else:** paste `instructions/universal.md`. It's read-only. If it can't reach GitHub,
     you can give it `exports/remote-brain-export.md`, but that file gathers **all** your approved
     memory into one document, so share it only with models you trust.

   Connector availability, write access and plan requirements vary by assistant and change often.
   If a step doesn't match what you see, check that assistant's current help pages.

7. **Run the first-time test.** In a fresh chat with an assistant that has write access:
   1. **Read:** "What does my Remote Brain say about my preferences?" It should quote your file.
   2. **Propose:** tell it something durable ("I've switched to working Mondays to Thursdays"). With
      autonomy paused, it should create a file in `proposals/`, not edit `memory/`.
   3. **Approve:** "Approve that proposal." It should apply the change to the right file, with
      `RB-Auth: approved` in the commit message.
   4. **Verify:** open the commit on GitHub and check the change and the `RB-` lines.
   5. **Optional, later:** once you trust it, say "resume autonomy."

8. **Optional:** if you or an assistant commit from a local clone, run
   `git config core.hooksPath scripts/hooks` to block obvious secrets before they're committed.

## About the sensitive-data check

Automated checks detect some common credential formats (API keys, tokens), possible card numbers and
US Social Security numbers. **They can't guarantee your repository contains no confidential data.**

- The GitHub check runs **after** a push, so anything it finds is already in your history.
- The local hook (step 8) is optional and doesn't cover assistants writing through a connector.
- It checks the current files, not every past commit, and skips some file types.
- Email addresses and phone numbers only produce warnings.

**Deleting a file or reverting a commit does not erase it from Git history.** If a password or key
gets in, treat it as exposed and change it. Removing data from history completely needs a history
rewrite (for example `git filter-repo`) and a force-push.

## Day to day

- **Talk normally.** Assistants read Remote Brain when your question depends on your context.
- **"Flag that"** asks an assistant to record something now.
- **"Approve that" / "Reject that"** decides a proposal.
- **"Resume autonomy" / "Pause autonomy"** turns routine self-maintenance on or off.
- **"Undo <change>"** reverses one change and nothing else.
- **Mondays,** `reports/weekly-digest.md` lists pending proposals, files due for review, and how often
  you've had to correct each assistant.

## What to adjust

- `WRITING.md` → "Tiers of delegated authority": what assistants may change on their own when autonomy is on.
- `WRITING.md` → "One home per fact": record where each changing fact lives.
- `scripts/check_sensitive.py`: add patterns for anything else that must never be committed.
- `.github/workflows/maintain.yml`: schedules are in UTC.

## License

MIT. See `LICENSE`. Built at [neat.industries](https://neat.industries/).
