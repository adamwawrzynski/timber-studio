## Conventions
- Strict TDD; python tests tagged `@pytest.mark.requirement("<ID>.S<n>")`, one test per scenario. Run: `uv run pytest`.
- Do not change `Joint`, `Part`, `loop.py`, `events.py` or any verification check. `get_contacts` tests use a stub `GeometryKernel` with scripted numbers.

## 1. Port (lead)
- [ ] 1.1 Tests (RED) AGENT-LOOP-086.S3, S4, S5 (both state implementations, edit_parts rules, one-sided-joint lock bypass); `edit_parts` and the fixed lock rule in `parts_ops.py`, `ProjectState` protocol in `ports.py`

## 2. Joint tools (the reported problem; in `furniture_tools.py`, returned by `furniture_tools()`)
- [ ] 2.1 Tests (RED) AGENT-LOOP-084.S1-S5; `remove_joints`
- [ ] 2.2 Tests (RED) AGENT-LOOP-085.S1-S5; `update_joints` (dowel part sync, delta_mm)
- [ ] 2.3 Tests (RED) AGENT-LOOP-089.S1; id allocation in `add_joint`

## 3. Batches
- [ ] 3.1 Tests (RED) AGENT-LOOP-086.S1, S2; `remove_parts` and `move_parts`

## 4. Wiring and text
- [ ] 4.1 Tests (RED) AGENT-LOOP-088.S1-S3 (without `get_contacts` registration yet); `MUTATING_TOOLS`, `src/app.py`, `SYSTEM_PROMPT`, `guidance.py`; the non-design-changing list test over the specs a scripted run receives
- [ ] 4.2 Add the new phrases to `tests/test_system_prompt.py` and `tests/test_verify_guidance.py` (the other tool-name tests use `<=` and need no change)

## 5. get_contacts (last, separable)
- [ ] 5.1 Tests (RED) AGENT-LOOP-087.S1-S3; `src/agent/contact_tools.py` (kernel and `VerifyConfig` in the constructor, joint-free build, dowel pairs omitted, VERIFY-007 kernel error messages, phase hint `understand`); register in `src/app.py`

## 6. Verify and docs
- [ ] 6.1 Full test suite, pre-commit, `uv run python scripts/check_requirement_coverage.py --change add-joint-editing-tools`
- [ ] 6.2 After archive: regenerate `openspec/specs/agent-loop/architecture.md` (openspec-diagram-gen); update tool-name mentions in `docs/design/` only where they list the agent's tools
