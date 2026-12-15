# ADR: Ask first, behind a readiness gate

**Date:** 2026-12-15
**Status:** Accepted (approved by the user at the spec checkpoint)

## Context
AGENT-LOOP-043 told the agent to "state reasonable assumptions instead of asking many questions". A thin request ("a table") therefore produced a design built on guesses, and the user found out only after the model existed. The user wants the opposite default: before planning and designing, check that enough is known; if not, ask; if the user declines to answer, propose something and say what was assumed. `ask_user` (AGENT-LOOP-082) already blocks a run for an answer, but nothing makes the agent use it, and a prompt rule alone is not enforced (project principle: the harness enforces, the LLM does not decide whether it is done). Affected: AGENT-LOOP-043, AGENT-LOOP-082, WEB-FRONTEND-080; new capability `readiness` (READINESS-001 to 005).

## Decision
The harness gains a readiness gate. The agent calls `assess_readiness` before planning; code requires a furniture type and overall dimensions, the agent adds project-specific gaps. Until the latest assessment is ready, `set_plan` and the mutating tools are refused with `readiness_required`. The user can skip the questions for one run (reserved answer `__skip__`); the gate then opens and the agent records its assumptions as `inferred` requirements. `ask_user` may carry a `preview` that the web draws as a ghost in the 3D viewport, without creating a revision. The prompt rule changes from "assume" to "ask about gaps, assume only after a skip".

## Alternatives considered
- **Keep the current design (prompt only: assume, ask when stuck).** Costs nothing, but the cost is the problem: the guess is invisible until the model exists, and a prompt rule cannot guarantee the agent asks. Rejected.
- **A. Fixed checklist in code.** Deterministic and independent of the LLM, but rigid: it cannot express gaps specific to a project (finish, load, where it stands). Rejected as the only mechanism, kept as the minimum.
- **B. The agent alone judges readiness, the harness only forces a declaration.** Flexible, but the agent can declare "enough" while dimensions are unknown. Rejected as the only mechanism, kept as the extension on top of the minimum.
- **Chosen: C, hybrid.** Code minimum plus agent-declared gaps.
- **Show previews as a draft revision instead of a transient ghost.** Reuses the revision pipeline, but pollutes history and the verification state with a variant nobody accepted. Rejected.

## Consequences
- Positive: fewer designs built on guesses; assumptions become visible, confirmable requirements; the user stays in control through the skip button and the preview.
- Negative: every run, even a small edit of an existing design, starts with an `assess_readiness` call (one more tool call and one more step); simple requests may feel slower because the agent asks more.
- Accepted risks: the minimum only checks that a type and dimensions were supplied, not that they are sensible, and a user who always skips gets the old behaviour. Readiness is judged per run, so a gap the user answered in an earlier run must be restated by the agent (it can read it from the requirements).

## Links
- OpenSpec change: `add-readiness-gate`
- Capabilities: `readiness` (new), `agent-loop`, `web-frontend`
- Requirements: READINESS-001 to 005, AGENT-LOOP-043, AGENT-LOOP-082, WEB-FRONTEND-009, WEB-FRONTEND-080, WEB-FRONTEND-081
- Design: `docs/superpowers/specs/2026-12-15-readiness-gate-and-visual-questions-design.md`
