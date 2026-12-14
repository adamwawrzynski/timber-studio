## Why

The agent loop and backend (`add-agent-loop`, `add-backend-api`) are only worth building if their answers and effects visibly reach a user. There is no web app yet. This change builds the smallest browser client that proves the whole path: a user types a request, watches the agent's steps and answer stream in, and sees the resulting parts appear in a live 3D view.

It follows the v2 layout in `docs/design/v2-ui-reference.md` (screens 17, 18 and 28) and the shared contract in `docs/design/event-contract.md`.

## What Changes

- New `web/` app: Vite + React + TypeScript, React Three Fiber for the viewport, Vitest + Testing Library for tests, plain CSS driven by design tokens from `design-system/MASTER.md` (no Tailwind/Radix yet).
- Main view (screen 17): 56 px top bar, 440 px chat on the left, live 3D viewport filling the rest. No other permanent panel.
- Chat: composer, streamed assistant text, a "Run #N" card that renders `step.*` and `revision.created` events as an auditable log (icon + label + colour status, failures stay expanded).
- Step detail drawer (screen 18), reduced to input / output / error / raw event JSON.
- Viewport: renders the current revision's parts as boxes, updates on `revision.created` without an empty frame, supports part selection and a `@P-001` context chip in the composer.
- In-chat states (screen 28): no key, lost connection (auto-retry then manual retry, resuming from the last `seq`), budget reached.
- SSE client that resumes from the last seen `seq`, and a reducer that folds `AgentEvent`s into a Run view-model.
- i18n scaffolding (EN catalog, every string via `t()`), tokens as CSS variables, accessibility rules from the UI reference.
- Tooling: `scripts/check_requirement_coverage.py` also counts Vitest tests whose title carries a `[WEB-FRONTEND-00N.SM]` tag, so the repo's one-test-per-scenario rule covers the web app.

Not in this change: Assembly/Analysis tabs (shown disabled), Trace, History/Compare, References, Requirements, Parts list panel, Replay, revision/checks popover, Export, "⋯" menu, BYOK key entry, auth, exploded view slider, GLB loading, serving the built app from FastAPI.

## Capabilities

### New Capabilities
- `web-frontend`: the browser client — layout, project bootstrap, chat and run log, step drawer, 3D viewport with selection, in-chat system states, event-stream handling, tokens, i18n, accessibility, and requirement-coverage support for Vitest.

### Modified Capabilities
None. `openspec/specs/` is empty; the backend and agent capabilities are introduced by sibling changes.

## Impact

- New directory `web/` (package.json, pnpm lockfile, Vite/TS/ESLint/Vitest config, `src/`).
- `scripts/check_requirement_coverage.py` extended; new test under `tests/` for it.
- `.gitignore`: add `web/node_modules/`, `web/dist/`.
- Runtime dependency on the backend HTTP/SSE surface from `add-backend-api` (`/api` proxied by Vite to `127.0.0.1:8000`); unit tests do not need it (mocked `fetch`).
- New JS dependencies, kept minimal: react, react-dom, three, @react-three/fiber, @react-three/drei, lucide-react, @fontsource packages for Inter and JetBrains Mono; dev: vite, typescript, vitest, jsdom, Testing Library, @react-three/test-renderer, ESLint with jsx-a11y.
