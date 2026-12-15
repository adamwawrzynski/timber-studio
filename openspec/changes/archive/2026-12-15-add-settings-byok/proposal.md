## Why
Phase 8 of the UI v2 plan: the user must be able to bring their own key (BYOK), pick provider/model, limit cost per run and choose how much the agent may do on its own — and the app must be honest about where the key lives and never leak it. The UI must also adapt to deployments that turn features off (public demo).

## What Changes
- Runtime settings (provider, model, per-run budget, autonomy, detail level) served by `GET/PATCH /api/settings`, persisted in SQLite **without secrets**.
- Keys are accepted by `PUT /api/settings/keys/{provider}` and kept **in the backend process memory only** (never in SQLite, events, logs, responses). `GET /api/config` reports `key_storage` so the UI claims "kept in memory, never written to disk" only when true.
- Connection test endpoint; an invalid key blocks starting a run with an inline reason.
- Autonomy `agentic | ask`, enforced by the harness: in `ask` mode mutating tools fail with `approval_required` until the user grants a one-run approval.
- Budget: limits apply to every new run, `POST /api/settings/budget/raise` (the "Raise limit" action), per-run budget meter and cost estimate from a model catalog with capability notes (vision, tool calling).
- Capability flags `live_agent`, `byok`, `custom_code` in `/api/config`, enforced by the backend and reflected by the UI.
- Web: Settings panel, budget meter, approval callout, "Raise limit" wired to the backend, capability-aware UI.

## Capabilities
### New Capabilities
- `settings`: runtime settings, BYOK key handling, capability flags, autonomy, budget, Settings UI.

### Modified Capabilities
- `backend-api`: BACKEND-API-004 — `GET /api/config` is no longer exactly `{provider, has_key}`; it keeps both keys and gains more (SETTINGS-004). Scenarios S2/S3 are reworded from equality to containment. AGENT-LOOP-010 (no secrets) is extended, not changed, by SETTINGS-002.

## Impact
New `src/settings/` (runtime state, catalog, autonomy guard), `src/store/settings.py`, `src/api/settings_routes.py`, `web/src/settings/`. Additive edits: `src/api/runs.py` (`Settings` becomes mutable and gains fields, `api_key` hidden from repr), `src/api/routes.py` (`/config` payload, one start-run guard), `src/api/app.py`, `src/app.py`, `src/store/sqlite.py`, `web/src/App.tsx`, `TopBar.tsx`, `BudgetCallout`, `Config` type. No ADR: no existing guarantee is reversed (`Settings` going from frozen to mutable is an internal detail; the key is still never persisted).
