---
name: pr-shepherd
description: Shepherds the user's open pull requests (all of them, or the numbers given) to a green, merge-ready state — one worktree per PR, merge the latest base in (no rebase, no force-push), re-bump the SemVer version when dev moved, fix lint/hook/uv.lock churn and CI failures in separate commits, push, and watch CI — and escalates only real decisions (migrations, breaking changes, product choices, superseded PRs) to the user instead of acting. Never merges. Use when the user asks to "get my PRs green", "shepherd the PRs", "napraw CI na moich PR-ach", "ogarnij PR-y", or has a backlog of PRs failing on version-bump, conflicts, lint or lockfile churn.
---

# PR shepherd

Takes routine PR upkeep off the user: conflicts, version-bump races, lint and hook failures, `uv.lock` churn, red CI. It does the mechanical work and **escalates the decisions**. It never merges — merging is the user's call.

Different from the built-in `/ship` and `/steward` (current branch, this session, one PR): this skill sweeps **several PRs**, each in its own worktree.

## Input

Optional PR numbers (`args`). Without them: all open PRs authored by the user.

```bash
gh pr list --author @me --state open --json number,title,headRefName,baseRefName,isDraft,mergeable,statusCheckRollup,labels,url
```

## Step 1 — Triage every PR before touching any

For each PR record base branch, mergeability, CI state, labels and the changed-file list (`gh pr view <n> --json files`). Sort into:

| Class | Signal | Action |
|---|---|---|
| **WORK** | failing CI, conflicts, or behind base | shepherd it (Step 2) |
| **GREEN** | CI green, mergeable | report "ready to merge", do not touch |
| **ESCALATE** | DB migration, API contract break (major bump), dependency major bump, a product decision, a stacked PR whose parent is not merged, or the user previously said to leave it (e.g. a migration PR kept open on purpose) | comment/report only; do not push |
| **SUPERSEDED** | another PR or merged commit contains the same change | propose closing with an explanation; close only if the user said to |

Show the triage table. Escalated PRs are listed with the exact question the user has to answer. Draft PRs are WORK only if named explicitly.

## Step 2 — One worktree per WORK PR

```bash
git worktree add .worktrees/pr-<number> <headRefName>
```

(Fetch first; check out the PR branch, never create a new one.) Handle PRs **one at a time within a worktree, but PRs in parallel** via one Agent per PR (single message) when there are several — each owns only its worktree and branch. Agents must not touch other PRs' branches. Commands run separately, no `&&` chains; zsh: quote variables, no unquoted word-splitting.

In the worktree:

1. **Merge the latest base** — `git merge origin/<base>` (no rebase, no force-push, per `CLAUDE.md`). Resolve conflicts by understanding both sides; a conflict that needs a product or design decision becomes ESCALATE with the hunk quoted, and the merge is aborted (`git merge --abort`).
2. **Version bump.** CI's `version-bump` check wants the PR exactly one SemVer step above the base. After a merge, recompute:
   ```bash
   uv run --frozen python scripts/check_version_bump.py --base-ref origin/<base>
   ```
   If it fails, re-bump from the base's *current* version using the step the change deserves (`CLAUDE.md` table: patch / minor / major by what a consumer observes — never lower the step the PR already justified). Edit `version` in `pyproject.toml` and the package entry in `uv.lock` **by hand**; verify with `uv lock --check`. Never regenerate the lockfile.
3. **`uv.lock` guard.** After any `uv`/pre-commit command run `git diff --stat -- uv.lock`; if it changed and the task was not a dependency change, `git checkout uv.lock`. Use `uv run --frozen`.
4. **Lint, format, hooks, tests.** `uv run --frozen ruff check`, `uv run --frozen ruff format --check`, `uv run --frozen mypy src/`, the targeted tests, and the pre-commit hooks on the changed files. Fix the root cause; **never** `--no-verify`, never delete or skip a test to get green.
5. **Commits.** Fixes unrelated to the PR's purpose (end-of-file, formatting churn from the hooks) go in their own commit; the merge commit stays separate. Explicit `git add <file>`, never `git add -A`; conventional messages focused on why.
6. **Push** the PR branch (plain push; no force).

## Step 3 — Watch CI

```bash
gh pr checks <number> --watch
```

Run in the background and wait for the notification — do not poll with `sleep`. On a failure read the log (`gh run view <run-id> --log-failed`), find the root cause, fix, push, watch again. Stop after **3 fix iterations per PR** on the same failure and escalate it with the log excerpt rather than looping. A failure that is not caused by the PR (flaky infra, a broken base) is reported as such, not "fixed" by touching unrelated code.

## Step 4 — Stacked PRs

Before pushing a PR that other open PRs are based on (`gh pr list --base <headRefName> --state open`), note the dependents; after the push, check they still merge cleanly and report any that now need the same upkeep. Never retarget or rebase a child silently — list it.

## Step 5 — Closing status table

One row per PR: number, class, action taken, commits pushed, final CI state, and "needs your decision" with the concrete question. Then:

- ready to merge (green) — the user merges
- escalated — with the question
- still running (CI pending) — never end the turn claiming success while a check is pending
- worktrees left (`worktree-cleanup` removes them after the merge)

## Guardrails

- Never merge, never close a PR unless told to, never mark a draft ready.
- Never force-push, never rebase a pushed branch, never `--no-verify`, never `git add -A`.
- Never regenerate `uv.lock`; edit only the version line by hand and use `uv run --frozen`.
- Migrations, breaking changes, major dependency bumps and product decisions are escalated, not decided.
- Do not weaken or delete tests, lint rules or CI checks to turn a PR green.
- Agents own one PR each and never touch another PR's branch or the main checkout.
- At most 3 fix iterations per failure per PR, then escalate.
