---
name: worktree-cleanup
description: Cleans up git worktrees and branches after their pull requests are merged or closed — lists every worktree under .worktrees/, classifies each (merged, closed, open, dirty, unpushed), shows the plan, then removes only the safe ones together with their local and remote branches and prunes stale refs. Never touches worktrees owned by other tools (.ai/cezar/worktrees, .claude/worktrees), dirty or unpushed worktrees, or branches whose PR is still open. Use when the user says "clean up worktrees", "po merge posprzątaj", "remove merged branches", or right after a PR was merged.
---

# Worktree cleanup

Removes the leftovers of finished work: `.worktrees/<name>/` checkouts and their branches once the PR is merged or closed. Deletion is irreversible for unpushed work, so the skill **classifies first, shows the plan, and deletes only what is provably safe**.

## Scope

- **In scope:** worktrees whose path is under `<repo>/.worktrees/`.
- **Out of scope, never touched:** `.ai/cezar/worktrees/*` (another tool's review worktrees), `.claude/worktrees/*` (agent-managed, removed by the harness), and the main checkout. List them in the report as "not touched".
- If the user names specific worktrees or branches, restrict the scope to those.

## Step 1 — Inventory

```bash
git fetch --prune origin
git worktree list --porcelain
```

Keep the entries under `.worktrees/`. For each one record: path, branch, HEAD SHA.

## Step 2 — Classify each worktree

For each in-scope worktree gather, with separate commands (zsh: quote variables, no unquoted word-splitting):

1. **Dirty?** `git -C <path> status --porcelain` — any output means uncommitted or untracked work.
2. **Unpushed commits?** `git -C <path> log origin/<branch>..HEAD --oneline` (if `origin/<branch>` does not exist, the whole branch is unpushed — list `git log origin/dev..HEAD --oneline`).
3. **PR state.** `gh pr list --head <branch> --state all --json number,state,mergedAt,baseRefName,url`. No PR at all is its own state.
4. **Stacked children.** `gh pr list --base <branch> --state open --json number,headRefName` — a branch that is the base of an open PR must not be deleted yet; its child needs retargeting first.
5. **Merged into dev/main without a PR?** `git merge-base --is-ancestor <branch> origin/dev`.

| Class | Condition | Action |
|---|---|---|
| **REMOVE** | PR merged (or closed and the user said it is obsolete), clean, no unpushed commits, no open child PR | remove worktree + local branch + remote branch |
| **KEEP — open** | PR open | leave |
| **KEEP — dirty** | uncommitted/untracked files | leave, list the files |
| **KEEP — unpushed** | commits not on `origin/<branch>` and not merged | leave, list the commits |
| **KEEP — has child PR** | open PR based on this branch | leave, name the PR |
| **ASK** | no PR and not an ancestor of `origin/dev`; or PR closed without merge | ask the user per worktree |

A squash-merged PR is not an ancestor of `dev`; trust the PR state (`mergedAt`) from `gh`, not ancestry, for those.

## Step 3 — Show the plan, then confirm

Print one table: worktree, branch, PR (number, state), class, action. For ASK entries use **AskUserQuestion** per entry ("Usuń", "Zostaw"). For the REMOVE group, deletion of clean, merged, fully pushed work does not need a separate confirmation when the user asked for the cleanup in this request; if the cleanup was triggered by a merge in passing and not asked for, show the plan and ask once.

## Step 4 — Execute (REMOVE entries only)

For each entry, in this order, one command at a time:

```bash
git worktree remove <path>
git branch -d <branch>
git push origin --delete <branch>
```

- Use `git worktree remove` **without** `--force`; if it refuses, the worktree turned out dirty — move the entry to KEEP and report why. Never add `--force` to get past it.
- Use `git branch -d`, not `-D`. For a squash-merged branch `-d` refuses because the commits are not ancestors; after confirming `mergedAt` from the PR, `-D` is acceptable for that branch only, and say so in the report.
- Delete the remote branch only if it still exists (`git ls-remote --exit-code --heads origin <branch>`) — GitHub may have deleted it on merge.
- Never delete `main`, `dev` or the branch of the current checkout.

Then prune:

```bash
git worktree prune
git fetch --prune origin
```

Local build artifacts that live inside the removed worktree (virtualenvs, caches) go with it; if a worktree held an experiment's results that were never committed, that is caught earlier as dirty/untracked and the worktree is kept.

## Step 5 — Closing status block

- removed: worktree, branch (local / remote)
- kept, with the reason for each (open PR, dirty, unpushed, child PR)
- not touched: out-of-scope worktrees, listed by path
- `git worktree list` after the cleanup
- anything that needs the user's decision (ASK entries left unanswered, stacked PRs that now need retargeting)

## Guardrails

- Never remove a dirty worktree or one with unpushed commits, and never use `--force` on `git worktree remove`.
- Never touch `.ai/cezar/worktrees/*` or `.claude/worktrees/*`.
- Never delete a branch whose PR is open or that is the base of an open PR.
- `git branch -D` only for squash-merged branches whose PR shows `mergedAt`, and only after saying so.
- No `git reset --hard`, no force-push, no deleting `main`/`dev`.
- Does not merge or close PRs — that is the user's decision; this skill only cleans up after it.
