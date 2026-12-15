## Why
Phase 5.2 of the UI v2 plan: requirements ("shelf height 40 cm", "oak") are persistent project entities, not chat text. Today the agent forgets them between runs and a changed requirement does not invalidate earlier checks.

## What Changes
- `Requirement` entity (`REQ-001`, text, priority, source, status, timestamps), SQLite table, CRUD endpoints under `/api/projects/{id}/requirements`.
- Agent tools `add_requirement`, `update_requirement`, `get_requirements`; inferred requirements are created `proposed`, the user confirms or removes them.
- `CheckResult.requirement_ids` (default empty) and a read-time hook in `GET /projects/{id}/verification`: a check that depends on a requirement edited after the check ran becomes `STALE` with the requirement id in its message; unrelated checks are untouched.
- System prompt asks the agent to name changed `REQ-xxx` ids in revision summaries (the recorded "why" of the next revision).
- Web: Requirements panel replacing the chat, requirement chips in chat, "N requirements preserved · M updated" toast.

## Capabilities
### New Capabilities
- `requirements`: requirement entity, API, agent tools, staleness link to checks, web panel.

### Modified Capabilities
None (the new `requirement_ids` field is additive and specified in REQUIREMENTS-004).

## Impact
New `src/domain/requirements.py`, `src/store/requirements.py`, `src/api/requirements_routes.py`, `src/agent/requirement_tools.py`, `src/verify/requirement_staleness.py`, `web/src/requirements/`. Additive edits: `src/store/sqlite.py`, `src/api/app.py`, `src/app.py`, `src/verify/models.py`, `src/api/verification_routes.py`, `src/agent/prompts.py`, `web/src/App.tsx`, `web/src/components/TopBar.tsx`, `web/src/i18n/`. No ADR: purely additive, nothing reversed.
