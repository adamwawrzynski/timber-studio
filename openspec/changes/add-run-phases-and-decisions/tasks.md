## 1. Backend schema and loop (AGENT-LOOP-100..102, BACKEND-API-100)

- [x] 1.1 Failing tests `[BACKEND-API-100.S1-S3]` (new fields, old events, SSE replay); implement `events.py` (Phase literal, `decision_id`, `revision_id`, `DecisionRecordedPayload`, event type registered)
- [x] 1.2 Failing tests `[AGENT-LOOP-100.S1-S2]`; `Tool.phase` hint (`get_project_summary`, `verify_design`), loop derives the phase
- [x] 1.3 Failing tests `[AGENT-LOOP-101.S1-S2]`; loop emits `decision.recorded` and `decision_id` on steps
- [x] 1.4 Failing tests `[AGENT-LOOP-102.S1-S2]`; loop sets `revision_id` on `step.finished`
- [x] 1.5 `docs/design/event-contract.md` updated (additive section "UI v2 additions")

## 2. Web (WEB-FRONTEND-100, 101)

- [x] 2.1 `types.ts` (events, `StepView`, `RunView.decisions`), fixture `run.phases.json`, failing tests `[WEB-FRONTEND-100.S1-S3]`, implement `runReducer.ts`
- [x] 2.2 Failing tests `[WEB-FRONTEND-101.S1-S2]`; `format.ts` `groupPhases` + `phase.*` i18n keys

## 3. Verify

- [ ] 3.1 `uv run pytest`, `uv run pre-commit run --all-files`, `pnpm test`, requirement coverage clean
