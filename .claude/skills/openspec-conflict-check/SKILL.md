---
name: openspec-conflict-check
description: Reviews an OpenSpec change's proposed spec delta(s) against the canonical specs in openspec/specs/ and any other pending (unarchived) changes touching the same capability, looking for contradicting, duplicated, or overlapping requirements that `openspec validate` does not catch (it only checks delta syntax — SHALL/MUST wording, scenario blocks — never cross-references against the canonical spec or other pending changes). Delegates the actual comparison to a lightweight model (haiku) per capability, one call per capability so findings stay scoped. Always reports which spec file paths were checked, even when no conflict is found — an explicit "no conflict detected, manual verification still recommended" rather than silence. Use when creating or reviewing an OpenSpec change (proposal/spec.md), before archiving a change, or whenever the user asks to check for spec conflicts, contradictions, or duplicate requirements.
---

# OpenSpec Conflict Check

`openspec validate` only checks that a change's delta spec is well-formed (SHALL/MUST present, every requirement has a `#### Scenario:` block). It does **not** check whether a `MODIFIED` heading actually matches something in `openspec/specs/`, whether an `ADDED` requirement duplicates an existing ID with different behavior, or whether two still-unarchived changes are quietly proposing incompatible things for the same requirement. This skill fills that gap, explicitly, before archive time.

## When to use

- Right after `/opsx:propose`, `/opsx:new`, or `/opsx:ff` produces a spec delta, before the user reviews/approves it.
- Before running `/opsx:archive` on a change.
- Whenever the user asks to check for conflicts, contradictions, or duplicate requirements between an in-progress change and the existing specs.

## Step 1 — Resolve the target change

If a change name was passed as an argument, use it. Otherwise:

```bash
openspec list --json
```

- If there is exactly one active (non-archived) change, use it.
- If there are zero, tell the user there is nothing to check and stop.
- If there is more than one, use **AskUserQuestion** to let the user pick — never guess which one they mean.

## Step 2 — Find every capability the change touches

```bash
openspec status --change "<name>" --json
```

Read `artifactPaths.specs.resolvedOutputPath` (a glob) and list the actual delta files under `openspec/changes/<name>/specs/**/spec.md`. Each subdirectory name under `specs/` is a capability.

## Step 3 — Gather the comparison set, per capability

For each capability `<cap>` touched by the change, collect (read with the Read tool, don't summarize from memory):

1. **Proposed delta**: `openspec/changes/<name>/specs/<cap>/spec.md` (the file you just found in Step 2)
2. **Canonical spec**: `openspec/specs/<cap>/spec.md` — if it doesn't exist yet, this is a brand-new capability; note that explicitly instead of treating it as an error.
3. **Other pending changes touching the same capability**: run
   ```bash
   openspec list --json
   ```
   and for every OTHER active change, check whether `openspec/changes/<other-name>/specs/<cap>/spec.md` exists. If it does, read it too — this is what catches two in-flight changes silently proposing incompatible things for the same capability before either one archives.

## Step 4 — Delegate the actual comparison to haiku

For each capability, spawn one **Agent** call with `model: "haiku"` (this is a targeted reading/comparison task, not something that needs a stronger reasoning model). Do not batch multiple capabilities into one call — keep findings scoped per capability so a conflict report is never ambiguous about which capability it concerns.

Prompt template (fill in the actual file contents, not just paths — the subagent has no filesystem context of its own unless you use subagent_type that grants Read; simplest is to inline the full text of each file directly in the prompt):

```
You are reviewing OpenSpec requirement specs for conflicts. You will NOT modify anything —
only report findings.

CANONICAL SPEC (openspec/specs/<cap>/spec.md):
<full file contents, or "— does not exist yet, this is a new capability —">

PROPOSED DELTA (openspec/changes/<name>/specs/<cap>/spec.md):
<full file contents>

OTHER PENDING CHANGES TOUCHING THIS CAPABILITY:
<for each: "openspec/changes/<other-name>/specs/<cap>/spec.md" + full file contents,
 or "— none —" if there were none>

Check specifically for:
1. CONTRADICTION: a requirement in the proposed delta describes behavior that directly
   contradicts a requirement in the canonical spec or in another pending change (e.g. one
   says the system MUST do X, another says it MUST NOT, or gives an incompatible value/limit).
2. DUPLICATE ID, DIFFERENT BEHAVIOR: an ADDED requirement whose heading/ID already exists
   in the canonical spec or another pending change, but describes different behavior.
3. STALE TARGET: a MODIFIED or REMOVED requirement whose heading does not match any
   requirement heading in the canonical spec verbatim (this will hard-fail at `openspec
   archive` time — flag it now so it can be fixed before that point).
4. OVERLAPPING SCOPE: two requirements with different headings that govern the same
   observable behavior in incompatible ways.

Respond in this exact format:

Spec files checked:
- <path 1>
- <path 2>
- ...

Verdict: CONFLICT FOUND | NO CONFLICT DETECTED

If CONFLICT FOUND, list each one as:
- Conflict N: <one-line summary>
  - Requirement A: <file path> — "<heading>" — quote the clashing text
  - Requirement B: <file path> — "<heading>" — quote the clashing text
  - Why they conflict: <one or two sentences>

If NO CONFLICT DETECTED, still say so explicitly and add exactly this line:
"No conflict detected — recommend manual verification before archiving."
```

## Step 5 — Aggregate and report

Present one section per capability, in this shape:

```
## <capability-name>

Spec files checked:
- openspec/specs/<cap>/spec.md
- openspec/changes/<name>/specs/<cap>/spec.md
- [any other pending changes' delta files]

Verdict: CONFLICT FOUND | NO CONFLICT DETECTED

[conflict details, or "No conflict detected — recommend manual verification before archiving."]
```

Do not silently drop the "no conflict" case — the user explicitly wants the checked paths and a stated non-finding every time, not just alerts.

## Guardrails

- Never edit any spec, proposal, or delta file — this skill only reads and reports.
- Never call `openspec archive` from within this skill.
- If a capability's proposed delta is completely new (no canonical spec, no other pending changes), still report it — "No conflict detected (new capability, nothing to compare against) — recommend manual verification before archiving."
- One haiku Agent call per capability, run them in parallel (single message, multiple Agent tool calls) when there is more than one capability — they're independent.
- Keep the orchestration (steps 1-3, 5) in the current session's model; only the actual per-capability comparison (step 4) goes to haiku.
