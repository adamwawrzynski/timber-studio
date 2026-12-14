---
name: openspec-full-cycle
description: Drives an OpenSpec change in two modes. `--plan "<description>"` creates the change, drafts all artifacts, runs the conflict check and a critical review by a fresh subagent, and ends at the owner's approval of the plan (the only human checkpoint). `--deliver <change>` then implements the approved change without human checkpoints - TDD, requirement coverage, spec/test drift, mutation testing, pre-commit loop, code-review loop, archive, SemVer bump, PR and CI repair - and stops at a PR that is ready for review. Use when the user describes something to add, fix or change and wants the whole OpenSpec flow driven, or when an autonomous worker is told to deliver an approved change.
---

# OpenSpec Full Cycle

Two modes. `--plan "<description>"` runs Steps 0-5 and ends at the owner's approval. `--deliver <change>` runs Steps 6-18 on
an approved change and has no human checkpoint; its completion condition is "the delivery gate passes and CI is green".
Without a mode, `--plan` is assumed. Deliver mode works in the worktree and on the branch it was given and never switches branches.

| Role | Alias in `Agent` calls | Intended model ID | Effort |
|---|---|---|---|
| Plan critic | `sonnet` | `claude-sonnet-5-5` | `high` |
| Code reviewer (stronger than the implementer) | `opus` | `claude-opus-5-5` | `high` |

Fallback: if an alias or ID cannot be called, use the current default model and say so in the PR and the final report.

Switches: the plan checkpoint and the code-review step can be switched off per class of tasks by the owner later, never by
the agent. A change to already archived specs (a delta that MODIFIES or REMOVES a requirement of `openspec/specs/`) always
needs the owner, whatever is switched off.

## Step 0 — Preconditions

```bash
openspec --version
```

If not installed, tell the user and stop. If a store applies (per the usual OpenSpec store-selection rule), carry `--store <id>` on every `openspec` command.

## Step 1 — Create the change

Derive a kebab-case name from the description (e.g. "add retry backoff for 429s" → `add-429-retry-backoff`), then `openspec new change "<name>"`.

## Step 2 — Draft every artifact yourself and write it to disk

Explore the codebase as needed; check `openspec/specs/` for a capability this touches so a modification is drafted as `MODIFIED Requirements`
against the real text, not invented. Draft and write, at the paths from `openspec instructions <artifact> --change "<name>" --json`:

1. `proposal.md` — Why / What Changes / Capabilities / Impact.
2. `specs/<capability>/spec.md` — delta with `## ADDED`/`## MODIFIED`/`## REMOVED Requirements`. For MODIFIED copy the whole existing block
   from the canonical spec first, never paraphrase. Every requirement gets a stable ID in its heading (`### Requirement: <CAPABILITY>-00N — <title>`),
   every scenario `#### Scenario: <ID>.S<n> — <title>`.
3. `design.md` — only for cross-cutting changes, new dependencies or real ambiguity.
4. `tasks.md` — each behavior a "write failing test" task followed by an "implement" task, ending with a verify group.

## Step 3 — Conflict check

Invoke the `openspec-conflict-check` skill for `<name>`. It catches what `openspec validate` misses: contradicting requirements, duplicate IDs with
different behavior, stale `MODIFIED` targets, overlap with the canonical specs and with other unarchived changes. Keep its per-capability verdicts and
checked paths for Step 5. Re-run it for any capability whose delta changes later.

## Step 4 — Plan critic

Run a fresh subagent that sees only the plan, not this conversation (never a fork):

```
Agent({ subagent_type: "general-purpose", model: "sonnet", effort: "high", description: "Critic of plan <name>",
  prompt: "Review the OpenSpec plan in openspec/changes/<name>/ (proposal, specs, design, tasks) and the canonical specs it touches. Do not edit files. Check: (1) assumptions - unstated or unjustified; (2) trade-offs - alternatives not weighed; (3) missing cases - scenarios, failure modes, callers; (4) whether the plan makes sense - scope, order, testability. List findings with the file and heading, then end with one line: VERDICT: approve or VERDICT: changes." })
```

On `changes`, revise the artifacts, re-run Step 3 for changed capabilities and run the critic again, at most 2 revision rounds. Then the plan
goes to the owner with the critic's open points. A critic finding that a decision-rights "must ask" item applies is shown to the owner as such.

## Step 5 — CHECKPOINT: the owner approves the plan

The single human checkpoint. Show the full draft (all artifacts together), the Step 3 results with the checked paths, and the critic's verdict and open points.
Ask with **AskUserQuestion**: "Approve, start delivery" / "I want changes" (a `CONFLICT FOUND` adds "Resolve the conflict first"; never let the owner approve
past an unacknowledged conflict). On changes, revise, re-run Steps 3-4 as needed and ask again. Then log the decision:

```bash
uv run python scripts/harness/plan_decision.py log --task "<name>: <one line>" --reviewer <approve|changes|escalate|skipped> --human <accepted|accepted_with_changes|rejected>
```

`--reviewer` is the critic's last verdict (`escalate` if it flagged a "must ask" item, `skipped` if the owner switched the critic off); `--human` is
`accepted` only when the owner changed nothing. After approval commit `openspec/changes/<name>/` and stop: plan mode ends here. The owner (or a
worker) starts `--deliver <name>`.

## Step 6 — Implement via TDD, in parallel where tasks are independent

Deliver mode starts here. Load `superpowers:test-driven-development`; every task, yours or delegated, follows RED then GREEN:

1. Write one failing test (`@pytest.mark.requirement("<ID>.<Sn>")`, one test per scenario) and confirm it fails for the right reason. If the code already
   exists, first write a deliberately wrong assertion, watch it fail on the real path, then correct it.
2. Implement the minimum, confirm GREEN and the surrounding suite, then tick the task in `tasks.md`.

Map the dependency shape of `tasks.md` before choosing. Implement shared foundations yourself first. Dispatch one subagent per independent group in
one message (prefer `subagent_type: "fork"`); each prompt names its task numbers and the ones out of scope (no shared files), demands strict TDD,
forbids editing `tasks.md` (you tick it from their reports) and carries the exact signatures, paths and requirement IDs already decided. After all
report, run lint, type check and the full relevant suite yourself across all changed files. With no real fan-out, work sequentially; do not parallelize for its own sake.

## Step 6b — Conditional: the change touches ML model training (PyTorch)

Decide once after Step 2 and again here whether the change touches how a PyTorch model is trained, evaluated or post-processed. If not, skip. If yes,
invoke `ml-training-perf-iteration`: the measured profile and the equivalence contract go into the proposal and the spec delta, the verbatim old
implementation is the oracle in the tests (prove they can fail first), and the before/after benchmark and the short real-training sanity run are done before Step 7
and reported in the PR.

## Step 7 — Requirement coverage, fix until clean

```bash
uv run python scripts/check_requirement_coverage.py --change "<name>"
```

Read the whole output. Fix every scenario with 0 or more than 1 test and every legacy requirement with 0 tests:
- Test exists but is untagged or mistagged: add the marker to the test that verifies the scenario's actual guarantee.
- No test verifies it: Step 6 was incomplete; write it (RED then GREEN) and tag it. Never invent an ID to paper over a gap.
- More than one test: delete only a genuinely redundant one; if one is mistagged, retag it to the requirement-level marker (no `.Sn`) instead of deleting it.
- The spec itself misses a scenario: edit the change's own delta spec under `openspec/changes/<name>/specs/`, never the canonical spec (only the archive writes
  it), and re-run Step 3 for that capability.

Repeat until zero missing, zero multiply covered, zero uncovered legacy requirements.

## Step 8 — Spec/test drift

```bash
uv run python scripts/check_requirement_test_drift.py --base <base>
```

`<base>` is the PR base ref (default `origin/dev`). A spec or a spec-linked test that changed without being part of this change is not yours to
"fix": if it is unintended, revert it; if it is intended, it needs the owner (escalate). Hardening in Step 9 adds tests, it never edits an existing requirement test.

## Step 9 — Mutation testing of the changed functions

Commit the work first (mutation runs in an isolated worktree from the committed state). Then:

```bash
uv run python scripts/harness/mutation_report.py functions --base <base>
```

For each listed function with logic, invoke `mutation-test-function` (one function per invocation, as that skill requires), target at least 80% of mutants
killed. Bring its added tests into the branch, then re-run Steps 7 and 8. Handle survivors one by one: add a test that kills it, or record why the mutant is
equivalent. A function without logic worth mutating (config, wiring, types) gets a one-line `not_applicable` reason. At most 3 rounds per function, then escalate.

Write the report to `$HARNESS_DATA_DIR/mutation/<HEAD sha>.json` in the schema documented in the docstring of `scripts/harness/mutation_report.py`
(default data dir `~/.harness-metrics/object-detection-schemat-symbols/`) and verify it with `mutation_report.py check --base <base>`. The file is named by the commit,
so after a commit that changes no `src/` code (archive, bump) copy it to the new sha and update `head`; a commit that changes a function needs a new run for it.
Scores, accepted survivors and `not_applicable` reasons go into the PR description.

## Step 10 — Local pre-commit loop

```bash
uv run pre-commit run --from-ref <base> --to-ref HEAD
```

Fix and repeat until every hook passes. Never `--no-verify`; never delete a test to make a hook pass.

## Step 11 — Code review loop (stronger model)

```
Agent({ subagent_type: "general-purpose", model: "opus", effort: "high", description: "Code review of <name>",
  prompt: "Invoke the code-review skill (Skill tool) with args `high <base>...HEAD`. Context: the approved plan is in openspec/changes/<name>/ (or the archive); check the code against its requirements. Do not edit files. List findings with file:line, then end with one line: VERDICT: approve or VERDICT: changes." })
```

Fix every finding, or write in the PR under "Assumptions" why not, then review again, until `approve`, at most 3 rounds, then escalate. After each fix round run
Step 10, and Step 9 for the functions a fix touched. If the implementer already runs on `opus`, use the strongest model available and say so in the PR.

## Step 12 — Archive

Invoke the `opsx:archive` skill for `<name>`; its delta-sync and completion checks run as normal, and there is no approval step. Archive only: nothing else is generated.
Re-run `uv run python scripts/check_requirement_coverage.py` on the canonical specs and commit the archive.

## Step 13 — SemVer bump

Choose patch, minor or major from what a consumer of the API or the pipeline output can observe, by the SemVer table in `CLAUDE.md`; when two levels fit take the higher.
Edit `version` in `pyproject.toml` and the package entry in `uv.lock` by hand (never regenerate the lockfile). Verify with `uv lock --check` and
`uv run python scripts/check_version_bump.py --base-ref <base>`. Commit; the reason goes into the PR.

## Step 14 — End-to-end level

Run the full-stack e2e only when `scripts/harness/e2e_required.py` exists and `uv run python scripts/harness/e2e_required.py --base <base>` prints `required` as its last line.
Then run the local stub-stack e2e (`deploy/test-e2e-manual-local.sh`), the same the gate runs. Never run it against real dev unless `docs/harness/decision-rights.md` allows it
(today it lists that as "must ask", so escalate), and never in CI. If the script does not exist, record "none (not available yet)". The level used goes into the PR.

## Step 15 — Final gate

```bash
scripts/harness/delivery_check.sh --base <base>
```

Make sure the mutation report exists for HEAD first (Step 9). A red group: fix, commit, repeat; still red after 3 rounds, escalate. A group shown as `n/a`
did not run: say so in the PR, never call it green.

## Step 16 — Pull request and push

Fill `.github/pull_request_template.md` completely in English: what and why; the OpenSpec change; Assumptions (the plan, every decision taken alone with its reason, mutation scores,
accepted survivors, `not_applicable` reasons, review findings not applied, model fallbacks); impact on metrics; risk; version bump and why; the e2e level.

```bash
git push -u origin <branch>
gh pr create --base dev --head <branch> --title "<conventional title>" --body-file <file>
```

Stage files explicitly (never `git add -A`). Never merge, enable auto-merge or approve the PR.

## Step 17 — CI watch and repair loop

Watch with `gh pr checks <pr> --watch` in the background and wait for its notification. For each failure read the failed log (`gh run view <id> --log-failed`), fix the cause in its own
commit, run Step 10 on the changed files, push, and watch again. The same failure after 3 rounds: escalate. If the `version-bump` check says the version equals the base because `dev`
moved, merge `origin/dev` (no rebase, no force-push) and bump again from the new version. Done when every check is green.

## Step 18 — Final summary

Report: change name and archive location, PR URL, the gate table, mutation scores, e2e level, escalations, and any model fallback.

## Escalation

Escalate instead of guessing when: a decision-rights "must ask" item applies (`docs/harness/decision-rights.md`); a gate, the pre-commit loop, the review loop or CI is still red after 3 rounds;
or the approved spec turns out to be wrong. Open a draft PR if none exists, set the `needs-human` label (`gh pr edit <pr> --add-label needs-human`), write in the description the question, the options and the option
you would choose and why, leave the branch consistent and stop. Once answered, record the decision under "Assumptions".

## Guardrails

- Exactly one human checkpoint plus the escalation conditions; the checkpoint is Step 5. No confirmation prompts for artifacts, tasks, commits, push or PR in deliver mode.
- Always run the Step 3 conflict check before Step 5 and again after any revision that changes a delta spec.
- Never skip TDD: watch a test fail before writing the code, whoever writes it. When Step 6 is parallelized, subagents never edit `tasks.md`.
- Never skip Step 7 or accept a non-clean coverage report. Edit only the change's own delta spec, never the canonical spec, except through the archive.
- Never weaken a check, threshold or test to get green; never use `--no-verify`.
- Archive (Step 12) happens before the bump, the gate and the PR, so the PR contains the archived change.
- Never merge a PR; the owner reviews code and specification and merges.
