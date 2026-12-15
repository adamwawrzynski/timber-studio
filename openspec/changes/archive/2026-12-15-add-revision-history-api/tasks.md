## Conventions
- Strict TDD: failing test first (RED), minimum code (GREEN). One test per scenario, `@pytest.mark.requirement("<ID>.S<n>")`. Run `/Users/adam.wawrzynski/Prywatne/furniture-agentic-designer/.venv/bin/python -m pytest` (the sandbox cannot write uv's cache).

## 1. Restore and diff (`src/api/revisions_routes.py`)
- [x] 1.1 Tests (RED) for BACKEND-API-040.S1-S3 and BACKEND-API-041.S1-S3 in `tests/test_api_revisions.py`
- [x] 1.2 Implement `make_revisions_router(store)` (restore, diff) and include it in `src/api/app.py`

## 2. Per-revision verification
- [x] 2.1 Tests (RED) for VERIFY-012.S1-S3 in `tests/test_api_verification.py`
- [x] 2.2 Refactor `latest_report` into `report_for(store, project_id, revision_id=None)`; add the route to `make_verification_router`

## 3. Docs and checks
- [x] 3.1 `docs/design/event-contract.md`: three endpoints; tick 3.1 items in `docs/design/implementation-plan.md`
- [x] 3.2 `pytest`, `ruff`, `pyrefly`, `check_requirement_coverage.py --change add-revision-history-api`
