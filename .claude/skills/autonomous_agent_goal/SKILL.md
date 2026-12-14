---
name: autonomous_agent_goal
description: Hands off an already-planned task to an autonomous worker agent that implements it end-to-end in an isolated git worktree, self-verifies against the target repo's tests/checkers, self-reviews via the code-review skill, and proactively notifies if blocked — without needing supervision during implementation. Use when the user wants to delegate an already-scoped task or approved plan to run unsupervised (optionally in parallel with other such tasks), invoked as autonomous_agent_goal with a task-or-plan reference and a completion condition (e.g. "autonomous_agent_goal docs/plans/2026-07-10-foo.md all tests pass and CLI prints the new flag").
---

# autonomous_agent_goal

Hands off an already-scoped task or an already-approved plan to the `autonomous-goal-worker` subagent, which implements it unsupervised inside an isolated git worktree. Use this when the user has already done their planning (e.g. via `brainstorming`/`writing-plans`) and wants to delegate execution — optionally running 2-3 of these in parallel — while keeping their own attention for the initial planning and the final human review.

## Reading the arguments

You'll receive free-text `args` from the user's invocation. From it, identify:

1. **Task or plan reference** — a description of what to build, or a path to an approved plan/spec doc.
2. **Completion condition** — the explicit, checkable condition that means the work is done (e.g. "all tests pass and the CLI accepts --foo").
3. **Review effort** (optional) — the `code-review` skill effort level the worker should use for its self-review pass (`low`/`medium`/`high`/`xhigh`/`max`). Default to `medium` if not stated.

If the completion condition is missing or genuinely ambiguous, **ask the user before dispatching anything** — do not guess and do not pass an ambiguous condition down to the worker (it will just re-surface as a blocked-notification later, wasting a full round trip).

## Dispatching the worker

Make exactly one `Agent` call:

- `subagent_type`: `"autonomous-goal-worker"`
- `isolation`: `"worktree"`
- `description`: a short (3-5 word) label for this goal
- `prompt`: the following, with the bracketed parts filled in:

```
Task / plan reference:
<task_or_plan_ref>

Completion condition:
<completion_condition>

Self-review effort level: <review_effort>

Follow your standing instructions (progress tracking via TaskCreate/TaskUpdate and NOTES.md, incremental hook-passing commits, no push/merge, runaway-loop guard, self-review via the code-review skill at the effort level above, PushNotification when blocked). Produce the final report format from your standing instructions when done.
```

## After dispatching

Tell the user, in one or two sentences: that the worker started in the background, that they'll get a notification on completion or if it's blocked, and that they can check progress anytime via `TaskList`/`TaskGet` or resume it directly via `SendMessage` if they want to add context before it gets blocked. Do not wait for it synchronously — return control to the user immediately.
