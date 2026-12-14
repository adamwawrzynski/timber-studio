---
name: mutation-test-function
description: Checks whether the unit tests covering a specific function (or small set of functions) are actually tight enough to catch behavior-changing bugs, by running Cosmic Ray mutation testing scoped to just that function and hardening the tests until at least 80% (ideally 100%) of mutants are killed. Runs in an isolated git worktree via a dedicated haiku-model agent so it never disturbs other in-progress sessions in the same repo. Use when the user asks to mutation-test a function, check "szczelność" (tightness/leak-proofness) of tests, or wants their tests hardened against Cosmic Ray survivors — for one function at a time, not a whole-file/whole-repo run.
---

# Mutation-Test a Single Function

Cosmic Ray only scopes at the module (whole file) level natively. Running it unscoped against a whole file wastes huge amounts of time mutating unrelated functions and makes the resulting report noisy and hard to act on. This skill delegates to a dedicated agent (`mutation-test-function`, running on a cheap model since the work is mechanical) that scopes precisely to the named function(s) by filtering the Cosmic Ray session database directly, then iterates on the tests until the mutation score clears the bar.

## Step 1 — Resolve the target

You need three things before delegating:

1. **Target function name(s)** — exact function name(s) as they appear in the source (no module prefix).
2. **Source file** — the file the function(s) live in.
3. **Covering test file/command** — the test file (or specific test node IDs) that already exercises the function(s). If the user doesn't specify, `grep` the test tree for calls to the function name to find it. Prefer the narrowest test selection that still fully covers the function's behavior (faster mutation runs) — a single test file is fine if that's what covers it.

If any of these can't be confidently resolved from the user's message or recent conversation context, use **AskUserQuestion** rather than guessing — mutation testing the wrong function wastes a full run.

## Step 2 — Confirm Cosmic Ray is available

```bash
grep -n "cosmic-ray" pyproject.toml
```

If it's not a project dependency, tell the user it needs to be added first (as a dev dependency) and stop — don't add it yourself unprompted.

## Step 3 — Delegate to the worktree agent

```
Agent({
  subagent_type: "mutation-test-function",
  isolation: "worktree",
  description: "Mutation-test <function name(s)>",
  prompt: "Target function(s): <exact name(s)>. Source file: <path>. Covering test file/command: <path or pytest node ids>. Repo root: this worktree. Follow your own procedure exactly: scope Cosmic Ray to just these function(s) via the mutation_specs.definition_name filter, run it, strengthen tests for every surviving/no-test mutant until the mutation score is at least 80% (aim for 100%), clean up the temporary Cosmic Ray config/session files, verify lint/type-check/tests pass, and report the before/after score with what you changed."
})
```

Since `isolation: "worktree"` agents run in the background, this call returns immediately — tell the user mutation testing has started in an isolated worktree and you'll report back when it finishes. Do not poll; you'll get a completion notification.

## Step 4 — Report back

When the agent finishes, relay its final report to the user as-is (target function, before/after mutation score, tests added/strengthened, any documented equivalent-mutant survivors, worktree path and branch for review). Do not merge or commit anything yourself — that's the human's call after reviewing the worktree diff.

## Guardrails

- One function (or a small, explicitly-related group of functions) per invocation — never point this at an entire file or module; that's what makes the run fast and the report actionable.
- Never skip Step 1's resolution step — an unscoped or wrongly-scoped run burns significant time before anyone notices.
- Never invoke this without `isolation: "worktree"` — mutation testing mutates source files on disk during execution; running it against the user's actual working directory would corrupt in-progress work in other sessions.
- If the user asks to mutation-test many functions or a whole module, say so explicitly and suggest running this skill once per function (or a small related batch) instead of one giant unscoped run.
