---
name: claude-lessons-from-errors
description: automatically convert mistakes, failed changes, regressions, reviewer feedback, or repeated corrections from Claude Code sessions into durable, concise CLAUDE.md rules. use when the user says to add a bug, mistake, lesson learned, failure, postmortem, or code review finding to CLAUDE.md, or asks Claude Code to remember a project-specific prevention rule. the skill decides whether CLAUDE.md is appropriate versus a test, lint rule, hook, script, or no action, then appends a minimal markdown rule safely.
---

# Claude Lessons from Errors

Use this skill to turn a mistake into a durable project instruction in `CLAUDE.md` without bloating the file.

## Core principle

Do not write a diary of mistakes. Convert each useful lesson into a short, actionable rule that future Claude Code sessions can follow.

Prefer this shape:

```md
- When changing API schemas, run `pnpm generate:api` and `pnpm typecheck:web` before completion.
```

Avoid this shape:

```md
- 2026-05-20: Claude broke frontend types after changing the API.
```

## Workflow

1. Understand the mistake from the current conversation, command output, diff, test failure, reviewer comment, or user description.
2. Decide the best prevention mechanism:
   - **CLAUDE.md rule**: use when the lesson is durable project knowledge that Claude should remember across sessions.
   - **Test**: use when executable behavior can prevent the regression.
   - **Lint/check/hook**: use when an automated guard can reliably catch the class of error.
   - **Documentation**: use when humans need a longer explanation.
   - **No action**: use when the lesson is one-off, temporary, obvious, or too narrow.
3. If CLAUDE.md is appropriate, write 1-3 concise bullet rules.
4. Prefer project-specific commands and paths over generic advice.
5. Append the rules under a stable section named `## Lessons learned / common mistakes` unless a better existing section clearly matches.
6. Report what changed and what other guardrail, if any, should be added later.

## Quality bar for CLAUDE.md rules

A good rule is:

- Durable: likely useful in future sessions.
- Actionable: tells Claude exactly what to do or avoid.
- Specific: names the subsystem, command, file pattern, or workflow.
- Short: usually one bullet, rarely more than three.
- Preventive: reduces the chance of a repeated mistake.

Do not add rules that are:

- Generic, such as “be careful” or “write better tests”.
- One-off task context.
- A blame log about what Claude did wrong.
- Better enforced by code, tests, linting, CI, or hooks.
- Secrets, credentials, personal data, or temporary environment details.

## Rule template

Use one of these forms:

```md
- When [trigger/context], [required action/check] before [completion/merge/editing related files].
- Do not [risky action]; instead [safe project-specific approach].
- Before [class of change], inspect [files/call sites/contracts] and run [command].
```

## Examples

Mistake: changed backend API response but forgot frontend types.

```md
- When changing API request/response shapes, update generated client types and run the frontend typecheck before completion.
```

Mistake: manually edited generated migrations.

```md
- Do not manually edit generated migration files; create a new migration using the project migration command instead.
```

Mistake: refactored shared utility without checking call sites.

```md
- Before refactoring shared utilities, search all call sites and run tests covering changed behavior.
```

## Updating CLAUDE.md

Use `scripts/add_lesson.py` to safely append approved rules. The script creates `CLAUDE.md` if it does not exist, creates the lessons section if missing, avoids exact duplicate bullets, and keeps a backup by default.

Default command:

```bash
python .claude/skills/claude-md-lessons/scripts/add_lesson.py --rule "- When changing API schemas, run \`pnpm generate:api\` and \`pnpm typecheck:web\` before completion."
```

If the skill is installed globally, use its actual script path. If the project stores skills elsewhere, adjust the path.

Multiple rules:

```bash
python .claude/skills/claude-md-lessons/scripts/add_lesson.py \
  --rule "- When changing API schemas, run \`pnpm generate:api\` before completion." \
  --rule "- Before marking API changes complete, run \`pnpm typecheck:web\`."
```

Custom target file:

```bash
python .claude/skills/claude-md-lessons/scripts/add_lesson.py --file ./CLAUDE.md --rule "- Before refactoring shared utilities, search all call sites."
```

## Response format

After updating, respond with:

```text
Added to CLAUDE.md:
- [rule]

Also recommended: [test/lint/hook/docs/no extra action]
```

If not updating CLAUDE.md, respond with:

```text
I would not add this to CLAUDE.md because [reason].
Better guardrail: [test/lint/hook/docs/no action].
```
