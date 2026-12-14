---
name: openspec-diagram-gen
description: Generates (or regenerates) a Mermaid flow diagram of the actual code paths behind an OpenSpec capability, annotated with that capability's requirement/scenario IDs, and saves it as openspec/specs/<capability>/architecture.md next to the capability's spec.md. Run this after /opsx:archive completes, once per capability the archived change touched — this turns a requirement list into a visual map of which code branch satisfies which scenario, and surfaces branches the spec/tests don't cover yet. The output file is fully regenerated each run, not hand-merged with prior contents; manual notes belong in the spec's requirement text instead. Use when the user asks to diagram, visualize, or map the architecture/flow of an OpenSpec capability, or right after archiving a change.
---

# OpenSpec Diagram Generation

A `spec.md` full of `### Requirement` / `#### Scenario` blocks tells you WHAT is guaranteed, but not WHERE in the code each guarantee lives, or what the actual decision tree looks like. This skill closes that gap: read the spec, read the real source it describes, and draw the flow — decision points, branches, terminal states — with each terminal/branch node linked back to the requirement ID and scenario that covers it.

## When to use

- Immediately after `/opsx:archive` finishes, for every capability the just-archived change touched (added, modified, or newly created).
- Whenever the user asks to diagram, visualize, or map the architecture/flow of a specific OpenSpec capability.

## Step 1 — Resolve which capability/capabilities to diagram

If invoked with a capability name or change name as an argument, use it directly. Otherwise, find the most recently archived change:

```bash
ls -dt openspec/changes/archive/*/ | head -1
```

List that change's `specs/` subdirectories — each one is a capability name. If there is more than one, diagram each independently (don't merge unrelated capabilities into one diagram).

## Step 2 — Read the current canonical spec

```
openspec/specs/<capability>/spec.md
```

Read the whole file. Note every `### Requirement: <ID> — <title>` and its `#### Scenario:` blocks — these are the labels you'll attach to the diagram later. Do NOT read the archived change's delta spec instead of this — the delta is a partial diff; the canonical spec is the merged, current truth.

## Step 3 — Find and read the real source code

The spec's requirement text names the functions/files it covers (e.g. backtick-quoted function names like `` `render_page_imagemagick` ``). Locate the actual implementation:

- If the spec or the archived change's `proposal.md`/`design.md` names the file path directly, read it.
- Otherwise, grep for the function/class names mentioned in the spec to find the implementation file.

Read the **full** function bodies involved — don't diagram from the docstring or from memory of what the spec says should happen. The diagram must reflect what the code actually does, including branches the spec doesn't mention yet (that's a real and valuable finding, not an error to hide).

## Step 4 — Build one Mermaid diagram PER function and PER class

Do not draw one combined flowchart for the whole capability. Each top-level function gets its own, separate `flowchart TD` diagram. Each class gets its own separate diagram covering its methods (one flowchart with the class's methods as labeled sections/subgraphs within that single class diagram is fine — the boundary that matters is function-or-class vs. the rest of the capability, not method-vs-method within one class).

For each function's (or class's) own diagram:

- One decision diamond (`{"..."}`) per branch point (if/try-except/loop-exit-condition).
- One rectangle (`["..."]`) per terminal action (return, raise, side effect).
- Round nodes (`(["..."])`) for start/end points.
- After laying out the flow, add dotted annotation edges (`-.->|"<REQ-ID>\nScenario: <name>"|`) from each terminal node to a `[[...]]` node representing that requirement — exactly one `[[...]]` node per requirement ID **referenced within that function/class's own diagram**. If the same requirement ID is satisfied by terminal states in more than one function, it gets its own `[[...]]` node repeated in each of those functions' diagrams — don't try to share one node across diagrams (Mermaid diagrams in separate code blocks can't reference each other's node IDs).
- If a branch in the real code has **no** corresponding requirement/scenario, still draw it — just don't give it a dotted annotation edge. This is the mechanism that surfaces spec/test gaps; don't paper over it by inventing a requirement to attach it to.

## Step 5 — Write the file

Save to `openspec/specs/<capability>/architecture.md`, with one heading and one fenced ```mermaid``` block per function/class:

```markdown
# <capability> — Code Paths

Diagram of `<source file path(s)>`, annotated with the requirement IDs from `spec.md`
that cover each path. One diagram per function/class.

## `<function_or_class_name_1>`

​```mermaid
<diagram for function/class 1>
​```

## `<function_or_class_name_2>`

​```mermaid
<diagram for function/class 2>
​```

<one more "## `<name>`" + ```mermaid``` block per remaining function/class>
```

Order the sections to match the order the functions/classes appear in the source file (top to bottom) — this makes the doc easy to cross-reference against the code.

If the diagrams surfaced branches with no requirement/scenario coverage, add one combined section after all the per-function/class diagrams:

```markdown
## Known gaps

- `<function_or_class_name>` / `<NodeName>` (`<what it does>`) has no corresponding requirement/scenario in `spec.md`.
```

List every gap found across all diagrams here, tagged with which function/class it's in. If there's no gap anywhere, omit that section entirely — don't write "no gaps found" filler.

This file is always fully overwritten on each run, not merged with a prior version. If a previous `architecture.md` had manual notes beyond an auto-derivable gap list, that content should already have been moved into the spec's requirement text (per the CLAUDE.md convention) — don't try to preserve it here.

## Guardrails

- Never edit `spec.md`, `proposal.md`, or any change/archive file — this skill only reads specs/code and writes `architecture.md`.
- One `architecture.md` per capability — never combine multiple capabilities into a single diagram file.
- Within that one file, one separate Mermaid diagram per function and per class — never merge multiple functions/classes into a single combined flowchart, even via subgraphs. If a function calls another function that's also separately diagrammed, note the call as a plain text edge or comment rather than pulling that function's internals into the caller's diagram.
- Diagram the REAL code, not a paraphrase of the spec text — read full function bodies before drawing.
- Don't invent requirement coverage for an uncovered branch just to make the diagram tidy; report the gap instead.
