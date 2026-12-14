## Execution notes

Strict TDD per task: write one failing test (marked `@pytest.mark.requirement("<ID>")` and `@pytest.mark.spec_requirement`),
watch it fail for the right reason, implement, watch it pass. Exactly one test per scenario ID.
Shared foundations (lead does first, directly): groups 1 and 2. After them, groups 3, 4 and 5 are independent and may be
done by parallel subagents (disjoint files; none edits `tasks.md`). Group 6 (runner seam) needs groups 1, 2 and 4 plus the
`add-backend-api` foundations (Group A, domain schemas and seam types); group 7 (integration) needs `add-backend-api` groups A,
B and C landed; group 8 is last. Sandbox: use `command uv` with `UV_CACHE_DIR=$TMPDIR/uvcache`; system `python3` is 3.9, use `uv run python`.

## 1. Foundations (lead, first)

- [x] 1.1 Confirm `src/domain/` from `add-backend-api` exports `Part`, `Revision` (if not yet merged, stub the import behind the same names and leave a note)
- [x] 1.2 Add `pydantic` runtime dependency and `anthropic` optional extra to `pyproject.toml`; register the `requirement` pytest marker; `command uv lock`
- [x] 1.3 Create `src/agent/` skeleton: `types.py` (`ChatMessage`, `ToolCall`, `ToolResult`, `AssistantTurn`, `Usage`, `Budget`, `RunResult`), `ports.py` (`ProjectState`, `PartNotFound`, `NewPart`), `providers/base.py` (`LLMProvider`, `ProviderUnavailable`), `testing.py` (`InMemoryProjectState`, `collect_events` helper that records `emit` calls)
- [x] 1.4 Test `InMemoryProjectState` allocates `P-001…`, numbers revisions from 1 and never reuses ids (supports AGENT-LOOP-004)

## 2. Core loop and tool registry (lead, first; everything else builds on it)

- [x] 2.1 Write failing test AGENT-LOOP-001.S1 (text-only run: no `run.started`, `assistant.*`, `run.finished`, usage)
- [x] 2.2 Implement `run_agent` skeleton (does not emit `run.started`): provider call, `on_text` → `assistant.delta`, `assistant.message`, `run.finished(completed)`, usage accounting (AGENT-LOOP-001.S1, AGENT-LOOP-005.S1 see 3.x)
- [x] 2.3 Write failing test AGENT-LOOP-001.S2 and AGENT-LOOP-010.S1 (provider exception → single `run.finished(failed, error=<ClassName>)` — AGENT-LOOP-001.S2 asserts `error == ClassName`, secret string absent from all events)
- [x] 2.4 Implement the single-shot `finish(status, error)` wrapper and class-name-only error reporting
- [x] 2.5 Write failing tests AGENT-LOOP-002.S1 and AGENT-LOOP-002.S2 (step pairing, observation fed back)
- [x] 2.6 Implement `Tool`/registry/`ToolSpec` derivation, step emission with `step-<n>` ids and `duration_ms`, and tool-result messages for the next turn

## 3. Failure handling, budgets, cancellation (independent group A)

- [x] 3.1 Write failing tests AGENT-LOOP-003.S1, .S2, .S3 (unknown tool, invalid input via pydantic, tool raises)
- [x] 3.2 Implement validation and error-as-observation handling
- [x] 3.3 Write failing tests AGENT-LOOP-006.S1 and .S2 (iteration limit, tool-call limit)
- [x] 3.4 Implement budget checks before provider and tool calls
- [x] 3.5 Write failing tests AGENT-LOOP-007.S1 and .S2 (cancel between tool calls; asyncio cancel mid-tool)
- [x] 3.6 Implement `cancelled()` checks and `CancelledError` handling (close open step, emit `run.finished(cancelled)`, re-raise)
- [x] 3.7 Write failing test AGENT-LOOP-005.S1 (multi-chunk deltas concatenate to message, one `message_id`) and make it pass

## 4. Demo tools and revisions (independent group B)

- [x] 4.1 Write failing tests AGENT-LOOP-004.S1, .S2, .S3 (add_part creates one revision + `revision.created`; summary is read-only; remove unknown id errors)
- [x] 4.2 Implement `add_part`, `remove_part`, `get_project_summary` (pydantic input models; mm sizes > 0; color `#rrggbb`) and `revision.created` emission after `step.finished` with `step_id` and `parts_changed`
- [x] 4.3 Write failing test AGENT-LOOP-004.S4 (recording port double sees all reads/writes) and make it pass
- [x] 4.4 Add the system prompt constant in `src/agent/prompts.py`

## 5. Providers (independent group C)

- [x] 5.1 Write failing test AGENT-LOOP-008.S1 (`plant_stand` scenario: ≥ 4 revisions in increasing order, final message mentions part count, `completed`)
- [x] 5.2 Implement `ScriptedProvider` (deterministic `call_<n>` ids, word chunking, exhausted-script fallback) and `plant_stand()`
- [x] 5.3 Write failing test AGENT-LOOP-008.S2 (two runs, identical normalized events) and make it pass
- [x] 5.4 Write failing tests AGENT-LOOP-009.S1 (stub client mapping both directions, usage) and AGENT-LOOP-009.S2 (missing key/package, no key material in message, no client call)
- [x] 5.5 Implement `AnthropicProvider` with injected-client support and lazy import

## 6. Runner seam (lead, after groups 1, 2, 4 and `add-backend-api` Group A)

- [x] 6.1 Write failing tests AGENT-LOOP-012.S1 and .S2 (`HandleProjectState` against a recording `ProjectHandle` double: one allocate + one commit with existing + new part; unknown id raises `PartNotFound`, no commit)
- [x] 6.2 Implement the structural `ProjectHandle` Protocol and `HandleProjectState` in `src/agent/state.py`
- [x] 6.3 Write failing tests AGENT-LOOP-012.S3 (`make_runner` with a provider factory returning `ScriptedProvider` and a stub `RunContext`: events via `ctx.emit`, no `run.started`, last is `run.finished`, revisions via `commit_revision`) and AGENT-LOOP-012.S4 (factory raising `ProviderUnavailable` with a secret in its message → exactly one `run.finished(failed, error="ProviderUnavailable")`, secret absent, runner returns normally)
- [x] 6.4 Implement `make_runner(provider_factory, tools, budget)` in `src/agent/runner.py` (factory called at run time; `ProviderUnavailable` caught → `run.finished(failed, error="ProviderUnavailable")` via `ctx.emit`)

## 7. Default composition and integration (lead, after `add-backend-api` groups A, B, C)

- [x] 7.1 Write failing test AGENT-LOOP-011.S1 (`create_default_app()` with scripted provider and temp `TIMBER_DB`: POST run over HTTP, events contain `run.started`, paired steps, `revision.created`, `assistant.message`, `run.finished` completed; `GET /projects/{id}` shows the parts)
- [x] 7.2 Implement `src/app.py::create_default_app()` (env settings, provider factory choice, `make_runner`; no provider is constructed at app startup)
- [x] 7.3 Write failing test AGENT-LOOP-011.S2 (provider `anthropic`, no key: app starts, `/config.has_key=false`, run ends `failed` with `error="ProviderUnavailable"`, no key material or exception message in stored events)
- [x] 7.4 Wire the anthropic provider factory (constructs `AnthropicProvider` from env inside the runner) so the missing-key `ProviderUnavailable` surfaces as `run.finished(failed, error="ProviderUnavailable")`

## 8. Verify (lead, last)

- [x] 8.1 Run `command uv run pytest` and confirm all agent tests pass together (cross-group interactions)
- [x] 8.2 Run `command uv run ruff check` and `command uv run ruff format --check`
- [x] 8.3 Run `command uv run pyrefly check src/`
- [x] 8.4 Run `command uv run python scripts/check_requirement_coverage.py --change add-agent-loop`; fix until every scenario has exactly one test
- [x] 8.5 Confirm no emitted event, error or log in the tests contains key material (grep test output for `sk-`)
- [x] 8.6 Smoke run: `command uv run uvicorn src.app:create_default_app --factory`, then `curl` create project, post a run, read `/api/runs/{id}/events`; stop the server by pid
