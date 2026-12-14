---
name: learn-from-interactions
description: reviews recent Claude Code session transcripts across all repositories to find inefficiencies, unnecessary tool calls, repeated mistakes, and friction the user hit, then produces a concrete optimization plan (per-repo CLAUDE.md rules, cross-repo conventions, and a pre-flight briefing for future sessions). use when the user asks to review recent Claude Code sessions/interactions, audit how Claude Code has been working, find what wasn't efficient, or wants a plan to improve workflow across one or many repos.
---

# Learn from Interactions

Cross-repository retrospective over raw Claude Code session transcripts (`~/.claude/projects/*/*.jsonl`). The goal is not a diary of what happened — it's a small set of durable, actionable changes: CLAUDE.md rules, memory updates, and things the agent should know before touching a repo or working across several at once.

## When to use

The user asks something like: "review my last interactions", "what wasn't working well", "find unnecessary tool calls", "make a plan to optimize our workflow", "what should Claude know before entering a repo". Default look-back window is 24 hours unless the user specifies otherwise.

## Workflow

### 1. Enumerate sessions

```bash
python3 ~/.claude/skills/learn-from-interactions/scripts/list_recent_sessions.py --hours 24
```

This lists every session file touched in the window, with `project_dir`, `cwd`, `git_branch`, turn/tool-call counts, and timestamps — across ALL projects, not just the current one. Use this list to decide scope before reading anything. If the user only cares about the current repo, filter to its `project_dir`; otherwise keep everything.

Skip sessions with `user_turns == 0` (empty/aborted) and sessions that are trivially short (e.g. 1 user turn, 1 assistant turn) unless the user wants full coverage.

### 2. Read transcripts in parallel, per project

Transcript JSONL structure (per line):
- `{"type": "user", "message": {"role": "user", "content": ...}, "timestamp": ..., "cwd": ..., "gitBranch": ...}`
- `{"type": "assistant", "message": {"content": [...blocks incl. tool_use...], "usage": ...}, "timestamp": ...}`
- Tool results come back as `tool_result` blocks in subsequent `user`-type records.
- Ignore `type` values other than `user`/`assistant` (mode markers, hook events, etc.) unless specifically investigating hook/session-start behavior.

Do **not** read every raw file into your own context — it burns tokens fast and most of it is irrelevant. Instead:

- If sessions span multiple repos, spawn one `general-purpose` agent per project (or per session, if a project has several long sessions) via the `Agent` tool, in parallel in a single message.
- Give each agent: the exact session file path(s), the repo name, and this instruction — read the transcript and report back only: (a) problems/errors the user hit, (b) inefficient or redundant tool-calling patterns (e.g. repeated failed reads, re-reading files already in context, unnecessary full-repo greps where a targeted lookup would do, redundant confirmation loops), (c) explicit user corrections or frustration, (d) repeated mistakes across turns, (e) anything that took visibly more turns/tool-calls than it should have. Cap the report to ~15 bullet points, most significant first.
- For very large sessions, tell the agent to sample: read the first N and last N turns plus any turn containing words like "no", "wrong", "don't", "stop", "actually", "revert" (these mark corrections) — full linear reads of huge transcripts are wasteful.

### 3. Synthesize across all reports

Once per-project reports come back, look for:

- **Repo-specific issues** — fixable with a CLAUDE.md rule in that repo (see the `claude-lessons-from-errors` skill's quality bar: durable, actionable, specific, short, preventive — not a blame log).
- **Cross-repo patterns** — the same mistake or inefficiency showing up in ≥2 repos points to a global fix: a global `~/.claude/CLAUDE.md` rule, a memory entry, a new/adjusted skill, or a settings/hook change (see `update-config` skill for the mechanism).
- **Unnecessary tool calls** — classify: (a) could have been answered from context already present, (b) could have been one call instead of several (e.g. sequential single-file reads instead of one targeted search), (c) redundant verification that added no new information.
- **Pre-flight insights** — facts the agent would have benefited from knowing at session start, before ever touching the repo: environment quirks, required setup steps, non-obvious constraints, naming/structure conventions, things that aren't in CLAUDE.md yet but caused friction because they weren't known upfront.
- **Cross-repo working insights** — when the user works in multiple repos in the same window, note anything about shared conventions, conflicting tooling/versions, credentials/env boundaries, or context-switching mistakes (e.g. running a command meant for repo A while cwd was repo B).

### 4. Produce the plan

Present a structured plan with these sections (skip any that are empty):

1. **Summary** — 2-4 sentences: what was reviewed (window, repo count, session count) and the headline pattern.
2. **Per-repo fixes** — for each affected repo: the problem, the fix, and whether it belongs in that repo's `CLAUDE.md`, a test/lint/hook, or a skill. Do not apply changes without asking — this is a plan, not an autonomous edit pass, unless the user has already asked you to apply it.
3. **Cross-repo fixes** — patterns spanning repos, with the proposed global change (global CLAUDE.md, memory, skill, or settings).
4. **Unnecessary tool-calling patterns** — concrete examples with file:line or turn references where possible, and the more efficient alternative.
5. **Pre-flight briefing** — a short list the agent should internalize before entering any of these repos again, and separately, before working across multiple of them concurrently.

Ask the user which fixes to actually apply (which CLAUDE.md files to edit, which memories to save, which skills/hooks to add) rather than applying all of them silently — this is a review-and-recommend skill, not an auto-remediation one.

## What NOT to do

- Do not dump raw transcript excerpts into the final report — synthesize, don't transcribe.
- Do not treat one-off, already-resolved mistakes as durable lessons; only patterns likely to recur are worth a rule.
- Do not silently edit CLAUDE.md files, memory, or settings — this skill produces a plan; applying it is a separate, explicit step.
- Do not read entire large transcripts serially in the main conversation — parallelize via subagents per project as described above.
