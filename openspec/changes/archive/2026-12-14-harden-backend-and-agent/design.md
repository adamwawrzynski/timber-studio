## Context

Every behavior here already exists and is exercised only incidentally. The change adds requirements/scenarios and one test
per scenario; it changes code in exactly one place (`Store.allocate_part_id` / `Store.create_revision`).

## Decisions

- ADDED requirements only, with IDs in reserved ranges (AGENT-LOOP-030..039, BACKEND-API-020..029) so parallel changes
  cannot collide. Existing requirement text (for example AGENT-LOOP-007, 009) is left untouched; new requirements
  reference it instead of restating it.
- Unknown project in the store raises `KeyError(project_id)`, mirroring `append_event` for an unknown run. Routes already
  answer 404 before reaching the store, so HTTP behavior is unchanged.
- Spec-only scenarios (behavior already correct) pass on first run; that is expected and noted in `tasks.md`. The store
  guard scenarios (BACKEND-API-023) are the only ones that start RED.

## Risks

None for users: no HTTP, event or schema change.
