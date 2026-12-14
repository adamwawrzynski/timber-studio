## Conventions

- Strict TDD: each "Test" task is written and seen failing (RED) for the right reason before its "Impl" task; then GREEN.
- Every Vitest test title starts with its scenario tag, exactly one test per scenario: `it("[WEB-FRONTEND-004.S2] resumes after a dropped stream", …)` (title on the same line as `it(`). Group E makes the coverage script count these.
- In this sandbox use `command pnpm …` if the `pnpm` shell wrapper fails with `listen EPERM`. Run from `web/`.
- Colour literals only in `styles/tokens.css` and `viewport/sceneTheme.ts` (WEB-FRONTEND-017); all strings through `t()` (016).
- Subagents never edit this file; the lead ticks checkboxes from their reports.

## 0. FOUNDATIONS — lead does these first, sequentially (groups A–E depend on them)

- [x] 0.1 Scaffold `web/`: package.json (scripts dev/build/test/typecheck/lint), Vite + React + TS strict, Vitest (jsdom, `setupTests.ts` with jest-dom), ESLint (jsx-a11y, react-hooks), `index.html`, `vite.config.ts` proxy `/api` → `http://127.0.0.1:8000`; add `web/node_modules/`, `web/dist/` to `.gitignore`; install deps; commit `pnpm-lock.yaml`. Done when `pnpm test` (no tests yet, `--passWithNoTests`), `pnpm typecheck`, `pnpm lint`, `pnpm build` all pass.
- [x] 0.2 Test (RED) `[WEB-FRONTEND-017.S1]` tokens parse test (`styles/tokens.test.ts`), `[WEB-FRONTEND-017.S2]` no-stray-hex scan test (`styles/noHex.test.ts`)
- [x] 0.3 Impl `styles/tokens.css` (all MASTER.md tokens + `--topbar-height`, `--chat-width`), `styles/base.css` (reset, typography, focus ring 2 px `--primary` + 2 px offset, `prefers-reduced-motion` rules), font imports in `main.tsx`
- [x] 0.4 Test (RED) `[WEB-FRONTEND-016.S1]`, `[WEB-FRONTEND-016.S2]` (`i18n/t.test.ts`)
- [x] 0.5 Impl `i18n/en.ts` (seed with all strings from the spec: "Design chat", "Agentic", "Working…", "Reconnecting…", "Attempt {n} of {max}", "Connection lost.", "Retry now", "Stay offline", "Budget reached.", "Stop here", "Live design needs a model key.", "Nothing designed yet", "Run #{n}", "Rev.{n} saved", status labels, drawer labels, composer placeholder "Describe a change…") and `i18n/t.ts` (`t`, `setCatalog`)
- [x] 0.6 `api/types.ts`: `Project`, `Part`, `Revision`, `Message`, `RunSummary` (`{run_id, status, created_at}`), `Config`, `AgentEvent` discriminated union per event type + payload types, `RunStatus`, plus shared `StreamStatus = {state:"open"}|{state:"reconnecting",attempt:number}|{state:"lost"}|{state:"offline"}` and `RunView`/`StepView` types (from design.md) so groups can code against them. `api/fixtures/*.json`: one full successful run (run.started, step pair for `add_part`, revision.created, assistant.delta×2, assistant.message, run.finished), an error-step run, a budget_exceeded run, a revision with 3 parts, project, messages, runs list (including a failed run with no assistant message), config variants.
- [x] 0.7 Test (RED) `[WEB-FRONTEND-018.S1]` error mapping and `[WEB-FRONTEND-018.S2]` 422 `detail` list joined into one message (`api/client.test.ts`); Impl `api/client.ts` (`getConfig`, `createProject`, `getProject`, `getMessages`, `listRuns`, `getRevision`, `startRun`, `getRun`, `cancelRun`, `ApiError`; `detail` string or list of `{msg}` → one string)
- [x] 0.8 Commit the foundation (children fork the committed tip); record the exported signatures of `api/client.ts`, `RunView`, `StreamStatus` in the dispatch prompts. (not needed: forks shared the working tree)

## A. Event stream + run view-model (independent) — files: `src/api/sse.ts(+test)`, `src/state/runReducer.ts(+test)`, `src/state/useRunStream.ts(+test)`

- [x] A.1 Test (RED) `[WEB-FRONTEND-005.S1]` step lifecycle, `[005.S2]` assistant text, `[005.S3]` duplicates/gaps/unknown types, `[005.S4]` run completion — using fixtures
- [x] A.2 Impl `runReducer.ts`: `initialRunState`, `reduce`, `foldEvents`, `summarizeOutput`, `runDurationMs`
- [x] A.3 Test (RED) `[WEB-FRONTEND-004.S1]` parser with chunk-split frames and comments (mock `ReadableStream`), `[004.S3]` closes on `run.finished`
- [x] A.4 Impl `sse.ts`: frame parser + `subscribeRun(runId, after, signal)` async iterator
- [x] A.5 Test (RED) `[WEB-FRONTEND-004.S2]` resume with `after=<lastSeq>` and discard of replayed events, `[004.S4]` gap → `GET /api/runs/{id}` resync; plus an untagged test that the retry delay grows with the attempt (injected `sleep`)
- [x] A.6 Impl `useRunStream.ts` (loop, retry/backoff max 5, `retryNow`, `stayOffline`, resync) exposing `{run, streamStatus, retryNow, stayOffline}`

## B. Shell, chat, run card, drawer (independent) — files: `src/App.tsx` is NOT here (see F); `src/components/TopBar.tsx`, `src/components/Chat/*` (except `states/`), `src/components/StepDrawer.tsx`, `src/state/useProject.ts` + tests

- [x] B.1 Test (RED) `[WEB-FRONTEND-001.S1]` landmarks + layout tokens, `[001.S2]` unavailable tabs (render `TopBar` + `Chat` + `Viewport` stub)
- [x] B.2 Impl `TopBar.tsx`, `Chat.tsx` shell with header chip "Agentic", layout CSS (`App.css`: grid with `--topbar-height`, `--chat-width`)
- [x] B.3 Test (RED) `[WEB-FRONTEND-002.S1]`, `[002.S2]` (also asserts runs list + `GET /runs/{id}` per run are loaded and each user message is followed by its run card), `[002.S3]` (mock `api/client`, `localStorage`)
- [x] B.4 Impl `useProject.ts` bootstrap (stored id, create, 404 replacement, messages, runs list, per-run events, current revision)
- [x] B.5 Test (RED) `[WEB-FRONTEND-003.S1]` submit, `[003.S2]` empty input, `[003.S3]` locked composer + Stop, `[003.S4]` 409 alert (no message appended, text kept), `[003.S5]` composer disabled while the POST is in flight and no message yet, `[003.S6]` 404/422/network failure alert, nothing appended
- [x] B.6 Impl `Composer.tsx` (Enter sends, Shift+Enter newline, Send/Stop, chip slot, disabled while POST pending), `useProject.send/cancel` (append the user message with its `run_id` only on 202; alert + keep text otherwise), `UserMessage.tsx`
- [x] B.7 Test (RED) `[WEB-FRONTEND-006.S1]` header + lines, `[006.S2]` errors expanded/`role="alert"`/running spinner, `[006.S3]` revision line, `[WEB-FRONTEND-015.S2]` StatusBadge not colour-only
- [x] B.8 Impl `RunCard.tsx`, `StepLine.tsx`, `StatusBadge.tsx` (Lucide icons: circle-check / octagon-x / loader / ban, text label via `t`), Run #N = index in the runs list (new run: `runs.length + 1`)
- [x] B.9 Test (RED) `[WEB-FRONTEND-007.S1]` drawer content incl. Raw, `[007.S2]` Esc closes and focus returns
- [x] B.10 Impl `StepDrawer.tsx` (non-modal `role="dialog"`, labelled, focus in on open, Esc, focus restore)
- [x] B.11 Test (RED) `[WEB-FRONTEND-008.S1]` streaming answer in one `aria-live` element, `[008.S2]` reload during active run subscribes with `after=7`, `[008.S3]` stored assistant message not rendered twice (shown once in its run card, user message directly before it), `[008.S4]` failed run without assistant text still shows its card, `[WEB-FRONTEND-014.S1]` Stop → cancel, `[014.S2]` failed run alert
- [x] B.12 Impl `AssistantMessage.tsx` (rendered inside `RunCard` from folded events only), transcript pairing of user messages with runs by `run_id` (stored assistant Messages ignored), history rebuild in `useProject` (`listRuns` + `getRun` per run, resume running), cancel/failed rendering in `RunCard`

## C. 3D viewport (independent) — files: `src/viewport/*` + tests, `src/state/useReducedMotion.ts(+test)`

- [x] C.1 Test (RED) `[WEB-FRONTEND-009.S1]` `partToMesh` mapping
- [x] C.2 Impl `partToMesh.ts`, `sceneTheme.ts` (floor/grid/selection colours)
- [x] C.3 Test (RED) `[WEB-FRONTEND-009.S2]` mesh count + empty state text (test-renderer for `PartsScene`, DOM for `Viewport` with mocked `Canvas`)
- [x] C.4 Impl `PartsScene.tsx`, `Viewport.tsx` (Canvas, lights, grid floor, `OrbitControls`, hint text, empty state, canvas wrapper `role="img"` + `aria-label`)
- [x] C.5 Test (RED) `[WEB-FRONTEND-009.S3]` revision swap keeps old parts until fetch resolves, failure keeps old + alert (`useRevisionTransition` + a `useCurrentRevision`-style hook receiving `fetchRevision` as a parameter)
- [x] C.6 Impl `useRevisionTransition.ts`, 300 ms opacity cross-fade
- [x] C.7 Test (RED) `[WEB-FRONTEND-010.S1]` click selects / empty click clears / Esc clears + card contents, `[010.S3]` pruning (props-driven: `Viewport` takes `selectedId`, `onSelect`; pruning is a pure `pruneSelection(parts, id)`)
- [x] C.8 Impl `SelectionCard.tsx`, selection outline via drei `Edges`, `pruneSelection`
- [x] C.9 Test (RED) `[WEB-FRONTEND-015.S3]` `useReducedMotion` true → immediate swap, `OrbitControls` `enableDamping=false`, no auto-rotate; Impl `useReducedMotion.ts` + wiring in `Viewport`

## D. In-chat states (independent) — files: `src/components/Chat/states/*` + tests (pure presentational components driven by props)

- [x] D.1 Test (RED) `[WEB-FRONTEND-011.S1]` callout + disabled composer flag via `<NoKeyCallout>` / `composerDisabled(config)` helper, `[011.S2]` `has_key: true` cases (scripted and anthropic)
- [x] D.2 Impl `NoKeyCallout.tsx`, `composerDisabled(config)` in `states/config.ts`
- [x] D.3 Test (RED) `[WEB-FRONTEND-012.S1]` `ReconnectingBanner` renders "Reconnecting…" and "Attempt 1 of 5" in an `aria-live="polite"` element (the growing delay is asserted by an untagged test in group A), `[012.S2]` `ConnectionLostCallout` with Retry now / Stay offline callbacks (props `streamStatus`, `onRetry`, `onStayOffline`)
- [x] D.4 Impl `ReconnectingBanner.tsx` (`aria-live="polite"`), `ConnectionLostCallout.tsx`
- [x] D.5 Test (RED) `[WEB-FRONTEND-013.S1]` budget callout text (iterations, `Rev.07`), "Stop here" dismiss; Impl `BudgetCallout.tsx`

## E. Requirement-coverage tooling for Vitest (independent) — files: `scripts/check_requirement_coverage.py`, `tests/test_check_requirement_coverage_web.py`, `pyproject.toml` (add pytest marker `requirement`)

- [x] E.1 Test (RED) in `tests/test_check_requirement_coverage_web.py`, loading the script with `importlib.util.spec_from_file_location`: `@pytest.mark.requirement("WEB-FRONTEND-019.S1")` tagged title counted exactly once for its ID (tmp dir with a `.test.tsx`; monkeypatch `TS_TESTS_DIR`); `@pytest.mark.requirement("WEB-FRONTEND-019.S2")` untagged `it(...)` and a non-test `.ts` file with the tag in a string contribute nothing. Add `requirement` to the pytest markers in `pyproject.toml` (the markers list currently has none, and `--strict-markers` is not set, but declare it anyway).
- [x] E.2 Impl in `scripts/check_requirement_coverage.py`: add `TS_TESTS_DIR`, `TS_TITLE`, `TS_ID`, `find_tested_ids_ts(path)`, and loop over `*.test.ts` / `*.test.tsx` under `TS_TESTS_DIR` in `find_all_tested_ids()`; update the module docstring (same-line title limitation). No change to pytest scanning or output.

## F. Integration — lead, after A–E are merged

- [x] F.1 Wire `App.tsx` + `main.tsx`: `useProject` + `useRunStream` + `Chat` + `Viewport` + `StepDrawer` + state callouts; selection context chip into `Composer`; revision label in `TopBar`; config fetch and no-key gating
- [x] F.2 Test `[WEB-FRONTEND-015.S1]` full-app accessible-names test with the error-run fixture (RED first against an unfinished wiring), plus an App-level smoke test (not tagged) that a full fixture run renders card, answer and mesh count
- [x] F.3 Test `[WEB-FRONTEND-010.S2]` selection → chip → request body `"@P-001 make it thicker"` (App-level, mocked client); Impl chip in `Composer`

## G. Verify

- [x] G.1 `cd web && command pnpm test` — all green
- [x] G.2 `command pnpm typecheck`, `command pnpm lint`, `command pnpm build` — clean
- [x] G.3 Repo checks: `uv run ruff check`, `uv run ruff format --check`, `uv run pytest -n auto -m "not e2e and not e2e_gcp and not integration and not slow" tests/` (use `command uv` if the wrapper fails)
- [x] G.4 `uv run python scripts/check_requirement_coverage.py --change add-web-frontend` — zero missing, zero multiply-covered; read the full output
- [ ] G.5 Manual run with the `run` skill: start the default app from `add-agent-loop` (`uvicorn src.app:create_default_app --factory`, scripted provider) and `pnpm dev`, send a message, confirm run card, streamed answer, parts in 3D, drawer, selection chip; take a browser screenshot of screen 17 (and 18 with the drawer open) and put it in the artifacts directory. If binding ports or a browser is not possible in the sandbox, say so and rely on G.1–G.4.
- [ ] G.6 Compare the screenshot with `V2Design` / `V2Detail` mockups; record deviations (expected: no "Related" strip, no checks counter, no viewport toolbar) in the final report
