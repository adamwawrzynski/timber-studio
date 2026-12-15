## Why
The agent designs from a guess when a request is thin ("a table"): the prompt tells it to assume instead of asking (AGENT-LOOP-043.S2). Wanted: before planning and designing, check that enough is known; if not, ask (Q&A mode); the user may skip, and then the agent proposes and records its assumptions. A question may be visual: the variant shows in the 3D viewport so the user can confirm it. Design doc: `docs/superpowers/specs/2026-12-15-readiness-gate-and-visual-questions-design.md` (approved).

## What Changes
- New tool `assess_readiness(furniture_type, overall_size_mm, missing)`. The harness requires a furniture type and overall dimensions (code, not LLM); the agent adds project-specific gaps in `missing`.
- A gate refuses `set_plan` and the mutating tools (`readiness_required`) until the run's last assessment is `ready` or the user skipped the questions.
- Skip: the reserved answer `__skip__` (new "Propose it yourself" button on the question card) ends Q&A for that run; `ask_user` then tells the agent to propose a design and record every assumption as an `inferred` requirement.
- `ask_user` takes an optional `preview` (list of `NewPart`); the web shows it as a translucent ghost in the viewport while the question is open. No revision is created.
- System prompt: ask about gaps by default; assume only after a skip.

## Capabilities
### New Capabilities
- `readiness`: assessment tool, gate, skip, visual question preview.

### Modified Capabilities
- `agent-loop`: AGENT-LOOP-043 and AGENT-LOOP-082 (ask_user input and skip output; communication rule changes from "state assumptions instead of asking" to "ask first, assume after a skip").
- `web-frontend`: WEB-FRONTEND-009 (empty state is not shown while a preview is drawn), WEB-FRONTEND-080 (skip button on the question card); adds WEB-FRONTEND-081 (preview layer).

## Ordering
WEB-FRONTEND-081 refers to WEB-FRONTEND-153 (diff overlay) from the unarchived `add-history-compare`: archive that change first.

## Impact
New `src/agent/readiness.py`, `web/src/viewport/PreviewScene.tsx`. Edits: `src/agent/questions.py`, `src/agent/prompts.py`, `src/app.py`, `web/src/ask/AskCard.tsx`, `web/src/App.tsx`, `web/src/viewport/Viewport.tsx`, `web/src/i18n/en.ts`, `docs/design/event-contract.md`. No new endpoint or event type (the preview travels in the `ask_user` step input). ADR: `docs/adr/2026-12-15-ask-first-readiness-gate.md`.
