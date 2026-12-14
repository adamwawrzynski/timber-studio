## Context

Greenfield `web/` app for Timber Studio. Visual source of truth: `docs/design/v2-ui-reference.md` (screens 17, 18, 28), mockups in `docs/design/mockups-v2/`, tokens in `design-system/MASTER.md`. Data contract: `docs/design/event-contract.md` (owned by `add-backend-api`). The slice exists to prove that agent answers and effects are captured and shown, so the UI stays minimal and everything else in v2 is explicitly out.

## Goals / Non-Goals

**Goals**
- Chat + live 3D view per screen 17, step drawer per 18, in-chat states per 28.
- Resumable event stream and a pure, well-tested event → view-model reducer.
- Whole app testable without WebGL, a browser or a backend (jsdom + mocked `fetch`).

**Non-Goals**
- Anything listed under "Not in this change" in the proposal. Mockup elements without data in this slice are dropped, not faked: "Related" strip, `Rev.06 ✓ 3 of 4 checks` (only `Rev.06` is shown), floating viewport toolbar, view cube, Assembled↔Exploded slider, Export, "⋯", the Why/Code drawer tabs, "Add key" / "Watch a recorded run" / "Raise limit" buttons.
- Routing, global state library, data-fetching library, Tailwind, Radix/shadcn. (MASTER.md proposes them but forbids dependencies "just in case"; plain CSS with tokens plus native elements covers this slice. Revisit when Popover/Tabs/Dialog complexity appears.)

## Decisions

### Toolchain
- `web/` with **pnpm**, Vite, React 18+, TypeScript (strict), React Three Fiber + drei, Vitest + jsdom + Testing Library (`@testing-library/react`, `user-event`, `jest-dom`), `@react-three/test-renderer`, ESLint (typescript-eslint, react-hooks, jsx-a11y), `lucide-react` (SVG icons, 20 px, stroke 1.75), `@fontsource-variable/inter` and `@fontsource/jetbrains-mono` (self-hosted, no CDN). Pin to current stable majors at scaffold time and commit `pnpm-lock.yaml`.
- Sandbox note: in this environment `pnpm`, `npm`, `uv`, `python3` are shell wrappers (safe-chain) that fail with `listen EPERM`. Use `command pnpm …` (the real binary). Network egress to the npm registry goes through the filtering proxy; if it is refused, report it, do not work around it.
- Scripts: `dev` (Vite on 5173, proxy `/api` → `http://127.0.0.1:8000`), `build`, `test` (`vitest run`), `typecheck` (`tsc --noEmit`), `lint` (`eslint .`).
- `.gitignore` gains `web/node_modules/` and `web/dist/`.

### Source layout (`web/src`)
```
main.tsx            entry, imports tokens.css + fonts
App.tsx             composes shell; owns <ProjectProvider>
i18n/               en.ts (catalog), t.ts (t(key, params), setCatalog for tests)
styles/tokens.css   MASTER.md tokens as CSS variables (+ --topbar-height, --chat-width)
styles/base.css     reset, focus ring, typography, reduced-motion rules
api/types.ts        contract types (Project, Part, Revision, Message, RunSummary, AgentEvent + payload union, Config)
api/client.ts       fetch wrappers, ApiError
api/sse.ts          SSE parser + subscribeRun()
api/fixtures/       JSON samples of events/revisions used by tests
state/runReducer.ts pure reducer + initial state + selectors (stepSummary, durationMs)
state/useRunStream.ts  hook: subscribe, retry/resume, resync, exposes {run, streamStatus}
state/useProject.ts bootstrap + messages + runs list + current revision + send/cancel actions
state/useReducedMotion.ts
components/TopBar.tsx
components/Chat/{Chat,Composer,UserMessage,AssistantMessage,RunCard,StepLine,StatusBadge}.tsx
components/Chat/states/{NoKeyCallout,ReconnectingBanner,ConnectionLostCallout,BudgetCallout}.tsx
components/StepDrawer.tsx
viewport/{Viewport,PartsScene,partToMesh,SelectionCard,sceneTheme}.ts(x)
```

### Component tree
```
App
├─ TopBar                      (banner: logo · project name · tabs · revision label)
├─ Chat  (region "Design chat", 440 px)
│   ├─ header: "Design chat" + static "Agentic" chip
│   ├─ transcript: per run in order — UserMessage (stored, matched by run_id) then RunCard[StepLine*, revision line, AssistantMessage from events]
│   ├─ state callouts (NoKey / Reconnecting / ConnectionLost / Budget) — in the stream, not modal
│   └─ Composer (chip @P-001, textarea, Send / Stop)
├─ Viewport (main)
│   ├─ <Canvas> PartsScene (meshes, Edges for selection, OrbitControls) — floor grid
│   ├─ SelectionCard, hint text, empty state
└─ StepDrawer (over the right side of the viewport, z-index 40; role="dialog", non-modal)
```

### Event stream (`api/sse.ts`, `state/useRunStream.ts`)
- `subscribeRun(runId, after, signal)` does `fetch('/api/runs/{id}/events?after=N')`, reads `response.body` with a `TextDecoder` and a small frame parser (split on blank line; fields `id`, `event`, `data`; lines starting `:` are comments; multi-line `data` joined by `\n`). It yields `AgentEvent`s through an async iterator and ends when the body ends.
- Why `fetch` and not `EventSource`: we need explicit control of the `after` cursor, attempt counting ("Attempt n of 5") and an offline stop, and a mocked `ReadableStream` is trivial to test in jsdom. `EventSource` also hides HTTP errors.
- `useRunStream(runId, initial)` loop: iterate events → `dispatch`; on iterator end/throw without `run.finished`: set `streamStatus = {state: "reconnecting", attempt}`; wait `min(500 · 2^(attempt-1), 8000)` ms (timers injectable via a `sleep` parameter for tests); resubscribe with `after = run.lastSeq`. After 5 failed attempts: `{state: "lost"}`; `retryNow()` resets the counter and resumes; `stayOffline()` sets `{state: "offline"}`. A successful event resets the counter. `run.finished` ends the loop.
- Gap handling: reducer sets `needsResync`; the hook fetches `GET /api/runs/{id}`, replaces state with the fold of `events` from `initialRunState`, clears the flag and continues with `after = lastSeq`.
- Chat history reload: `useProject` loads `GET /api/projects/{id}/messages` and `GET /api/projects/{id}/runs` (oldest first), then `GET /api/runs/{id}` for each listed run, folds the events, and starts `useRunStream` for any run still `running`. Run numbers are the 1-based index in the runs list; a run started in this session gets `runs.length + 1`. The transcript pairs each stored user message with the run whose id equals its `run_id`; only user Messages are rendered — assistant text comes solely from the run's folded events (stored assistant Messages are ignored, so nothing is shown twice). Runs without any assistant event or message still render a card (e.g. an early failure). (N+2 small requests on reload is acceptable for the slice.)
- Sending: the composer is disabled while `POST /runs` is in flight; on 202 the user message (text as sent, including any `@P-001 ` prefix) is appended with the returned `run_id` and `useRunStream` starts; on 409/404/422/network error an alert is shown, nothing is appended and the typed text is kept.

### Run view-model (`state/runReducer.ts`)
```
RunView { runId, status: "running"|"completed"|"failed"|"cancelled"|"budget_exceeded",
          provider, model, steps: StepView[], messages: Record<messageId,{text, final}>,
          messageOrder: string[], revisions: {id, number, summary, stepId, partsChanged}[],
          usage|null, lastSeq, startedAt, finishedAt|null, needsResync, error|null,
          events: AgentEvent[] }            // events kept for the drawer's Raw view
StepView { id, kind, name, phase, input, output|null, error|null, status: "running"|"ok"|"error",
           durationMs|null }
```
Pure `reduce(state, event)`: ignores `seq <= lastSeq`; sets `needsResync` and returns state unchanged if `seq > lastSeq + 1`; unknown `type` → unchanged except `lastSeq`. Result summary for a line: `output.summary` if a string, otherwise compact JSON truncated to 60 chars (`summarizeOutput`). Duration of a run: `finishedAt - startedAt` from envelope `ts`.

### Project state and effects
- `useProject` (plain `useReducer` + effects; no store library): bootstrap (localStorage key `timber.projectId`), `send(text)` (prefixes `@P-001 ` when a part is selected), `cancel()`, config fetch. On `revision.created` it fetches `GET /revisions/{number}` and swaps `currentRevision` only after success; a failure keeps the old revision and raises an alert. Revision label in the top bar: `Rev.NN`.

### Viewport and 3D testing in jsdom
- jsdom has no WebGL, so `<Canvas>` never mounts under test. The code is split so every behaviour is testable without it:
  - `partToMesh(part) → {size, position, rotation, color}`: pure, unit-tested (mm → m, degrees → radians).
  - `PartsScene({parts, selectedId, onSelect, onClear})` renders only three.js elements (`<mesh>`, `<boxGeometry>`, `<meshStandardMaterial>`, `<Edges>`). Tested with `@react-three/test-renderer` (headless scene graph): mesh count, colours, and `renderer.fireEvent(mesh, "click")` → `onSelect`. Clicking the floor/background mesh calls `onClear`.
  - `Viewport` wraps `<Canvas>` + `OrbitControls` + overlay DOM (hint, empty state, `SelectionCard`). In jsdom tests `@react-three/fiber`'s `Canvas` is mocked to render its children's DOM siblings only; overlay behaviour (empty state, selection card, Esc to clear, `aria-label` on the canvas wrapper) is tested through the DOM, with selection state held in `useProject`, not in R3F.
  - Cross-fade: `useRevisionTransition(parts)` keeps `{from, to, progress}`; 300 ms via `useFrame`, opacity only. With `useReducedMotion()` it returns the new parts at once. The state machine is unit-tested with fake timers; the visual fade is checked manually.
  - Rendering, lighting and camera framing are verified manually (see tasks). Accessibility: the canvas has `role="img"` and an `aria-label` summarising the part count; the selection card is an `aria-live="polite"` region. A keyboard-accessible parts list is **not** in this slice (screen 26), a known gap recorded in the risks.

### i18n
`i18n/en.ts` exports a flat catalog (`"composer.send": "Send"`, with `{n}`-style params). `t(key, params?)` looks it up, interpolates, falls back to the key and `console.warn`s once per missing key when `import.meta.env.DEV`. `setCatalog(partial)` exists for tests. No i18n library. All JSX text and `aria-label`s go through `t`.

### Tokens
`styles/tokens.css` transcribes MASTER.md: neutrals, brand, the six status text/tint pairs, viewport tokens, font families, type scale, 4 px spacing steps, radii, shadows, z-index scale, plus `--topbar-height: 56px`, `--chat-width: 440px`. Components use only `var(--…)`. A test parses the file and compares the values from MASTER.md; another scans sources for hex literals outside `tokens.css` and `viewport/sceneTheme.ts`. Status mapping in this slice: step `ok` → PASS tokens, `error` → FAIL tokens, `running` → neutral (`--ink-muted` on `--surface-sunken`) with spinner, run `cancelled` → NOT_EVALUATED tokens, `budget_exceeded` → WARNING tokens. Focus ring and reduced-motion rules live in `base.css`.

### Coverage tooling
`scripts/check_requirement_coverage.py` gets a minimal, additive extension: constants `TS_TESTS_DIR = pathlib.Path("web/src")`, `TS_TITLE = re.compile(r"""^\s*(?:it|test)(?:\.\w+)?\(\s*(["'`])(.*?)\1""")`, `TS_ID = re.compile(r"\[([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+(?:\.S\d+)?)\]")`; a function `find_tested_ids_ts(path)` returning `{id: ["<path>::<title>"]}`; and `find_all_tested_ids()` additionally loops over `TS_TESTS_DIR.rglob("*.test.ts")` and `*.test.tsx`. Existing pytest scanning and output are untouched. Limitation (documented in the script docstring): the title must be on the same line as `it(`/`test(`; `it.each` titles are not expanded.

## Risks / Trade-offs

- **No parts list** → the 3D selection has no keyboard equivalent in this slice (the UI reference requires one in screen 26). Accepted; selection card is announced politely, and the parts list is the next UI change.
- **N requests on reload** (one per run) instead of one `runs` endpoint. Fine for a slice; suggest `GET /projects/{id}/runs` later.
- **Own SSE parser** is ~40 lines but a place for subtle bugs; covered by chunk-boundary tests (004.S1).
- **R3F test renderer** is a dev dependency used for a small number of tests; if it proves brittle with the pinned R3F version, fall back to testing `partToMesh` + a thin `PartsScene` with a mocked `three` renderer and keep selection logic in plain functions.
- **Contract drift**: types are hand-mirrored; fixtures in `api/fixtures/` come straight from the contract tables, and the backend change must keep them valid. A later step can generate types from the FastAPI OpenAPI schema.
- **Tailwind/Radix deferred**: the drawer focus handling (Esc, focus return) is hand-written; keep it small and tested (007.S2).

## Open Questions

- None blocking. Ambiguities resolved here and to be mirrored in `docs/design/event-contract.md`: (1) the selected part is sent as a text prefix `@P-001 ` in `message` — the request has no separate context field; (2) "Run #N" is the 1-based index in `GET /projects/{id}/runs`; (3) run duration is derived from envelope timestamps; (4) `Raise limit` / `Add key` are not implemented because the backend has no endpoints for them.
