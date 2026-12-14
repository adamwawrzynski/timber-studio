## Execution notes

Strict TDD, one test per scenario ID with `@pytest.mark.requirement("<ID>")`. Most scenarios pin behavior that already works,
so their tests pass on first run (each was shown to fail when its source branch is broken: 11 targeted mutations, all killed); BACKEND-API-023 starts RED. Sandbox: `command uv`
with `UV_CACHE_DIR=$TMPDIR/uvcache`.

## 1. Agent loop

- [x] 1.1 AGENT-LOOP-030 S1-S2 (cancel at provider boundary) in `tests/test_agent_loop_limits.py`
- [x] 1.2 AGENT-LOOP-031, 032 (non-streaming, empty turn, async tool, empty message) in `tests/test_agent_loop_edges.py`
- [x] 1.3 AGENT-LOOP-033, 034 (Anthropic edges) in `tests/test_agent_providers.py`
- [x] 1.4 AGENT-LOOP-035 (scripted fallbacks) in `tests/test_agent_providers.py`
- [x] 1.5 AGENT-LOOP-036 (runner defaults) in `tests/test_agent_runner.py`

## 2. Backend

- [x] 2.1 BACKEND-API-020, 023 in `tests/test_store.py` (+ guard in `src/store/sqlite.py`)
- [x] 2.2 BACKEND-API-021 in `tests/test_api_sse.py`
- [x] 2.3 BACKEND-API-022 in `tests/test_api_cancel.py` / `tests/test_api_manager.py`

## 3. Verify

- [x] 3.1 pytest, pyrefly, ruff, requirement coverage, `openspec validate harden-backend-and-agent --strict`
