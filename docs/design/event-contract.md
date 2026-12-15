# Shared contract: backend ⇄ agent loop ⇄ web app (vertical slice 1)

Single source of truth for the three OpenSpec changes `add-backend-api`, `add-agent-loop`, `add-web-frontend`.
`add-backend-api` owns the schemas and HTTP surface; the other two consume them. Change this file and all three
specs together. Scope: prove that the agent's answers and effects are captured and shown in the web app. No skills,
no CadQuery/GLB, no auth, no BYOK UI, no LangGraph (see "Decisions").

## Decisions (made for this slice; revisit at the spec checkpoint)

- Backend: FastAPI + Pydantic v2 + stdlib `sqlite3`; SSE via `StreamingResponse` (no extra SSE dependency); `uvicorn`; `httpx` for tests.
- Agent loop: a small hand-written async loop (provider → tool calls → observe → repeat) with deterministic budgets. LangGraph is deferred to the checkpointing milestone; the loop sits behind `run_agent(...)` so it can be swapped.
- LLM providers: `ScriptedProvider` (deterministic, no key, used by tests and the "demo" mode) `AnthropicProvider` (optional extra `anthropic`, key from `ANTHROPIC_API_KEY`, lazy import) and `OpenAIProvider` (optional extra `openai`, key from `OPENAI_API_KEY`, default model `gpt-4.1-mini`, lazy import); select with `TIMBER_PROVIDER=scripted|anthropic|openai`.
- Demo tools (effects visible in the app): `add_part`, `remove_part`, `get_project_summary`. Geometry is a box primitive rendered by Three.js directly from the parts JSON (no CAD, no GLB yet).
- Sandbox tooling: use `command uv` / `command pnpm` (the shell wrappers fail), set `UV_CACHE_DIR=$TMPDIR/uvcache`; system `python3` is 3.9, so run repo scripts with `uv run python`.
- Layout: `src/domain/` (schemas), `src/store/` (sqlite), `src/agent/`, `src/api/`; frontend in `web/` (Vite + React + TypeScript + React Three Fiber + Vitest); Vite dev server proxies `/api` to `http://127.0.0.1:8000`.

## Domain schemas (`src/domain/`)

```
Part      { id: "P-001", name: str, kind: "box", size_mm: [x,y,z], position_mm: [x,y,z],
            rotation_deg: [x,y,z] = [0,0,0], material: str, color: "#rrggbb" }   # y is up; position is the box centre
Revision  { id: str, number: int (1-based per project), run_id: str|null, summary: str, parts: [Part], created_at }
Project   { id: str, name: str, created_at }
Message   { id: str, project_id, role: "user"|"assistant", text: str, run_id: str|null, created_at }
```

Part ids are allocated by the backend (`P-001`, `P-002`, …, never reused within a project). Every part-mutating tool call that
changes state creates exactly one new Revision; read-only calls create none.

## Event envelope (`src/domain/events.py`)

```
AgentEvent { seq: int (1-based, gap-free per run), run_id: str, project_id: str, ts: ISO-8601 UTC,
             type: str, payload: object }
```

| type | payload |
|---|---|
| `run.started` | `{ user_message_id, provider: "scripted"\|"anthropic"\|"openai", model: str }` |
| `assistant.delta` | `{ message_id, text }` (text chunk, append in order) |
| `assistant.message` | `{ message_id, text }` (final full text; replaces deltas) |
| `step.started` | `{ step_id, kind: "tool"\|"skill"\|"code"\|"check"\|"plan"\|"ask", name, phase: str\|null, input: object }` |
| `step.finished` | `{ step_id, status: "ok"\|"error", output: object, duration_ms: int, error: str\|null }` |
| `revision.created` | `{ revision_id, number, summary, step_id, parts_changed: [part_id] }` |
| `run.finished` | `{ status: "completed"\|"failed"\|"cancelled"\|"budget_exceeded", error: str\|null, usage: { input_tokens, output_tokens, iterations, tool_calls } }` |

Rules: `run.started` is emitted by the backend (before it calls the agent runner; provider/model come from backend settings) and is first, `run.finished` is last and exactly once. Every `step.started` is followed by a `step.finished`
with the same `step_id` (also on error and on cancel). The slice only emits `kind: "tool"`; the other kinds are reserved for the
UI icon set. `phase` is a free string; this slice's loop uses `null` and the UI shows a single "Work" group.

## HTTP API (prefix `/api`)

| Method + path | Behaviour |
|---|---|
| `GET /health` | `{ "status": "ok" }` |
| `GET /config` | `{ "provider": "scripted"\|"anthropic"\|"openai", "has_key": bool }` — `has_key` is true for `scripted` (offline demo, only selected explicitly), and false when the provider is anthropic or openai and its key is not configured |
| `GET /projects` | `[{ id, name, created_at, updated_at, message_count, revision_count }]`, newest activity first (`updated_at` = latest message/revision/run or `created_at`); `[]` when there are none |
| `POST /projects` `{name}` | 201 `Project` |
| `GET /projects/{id}` | `{ project, current_revision: Revision\|null }`; 404 `{detail}` if unknown |
| `GET /projects/{id}/messages` | `[Message]` oldest first |
| `GET /projects/{id}/runs` | `[{ run_id, status, created_at }]` oldest first (includes runs that never produced an assistant message); 404 unknown project |
| `GET /projects/{id}/revisions` | `[Revision]` without `parts`, plus `parts_count`; `GET /projects/{id}/revisions/{number}` returns the full `Revision` |
| `POST /projects/{id}/runs` `{message}` | 202 `{ run_id }`; stores the user Message (its `run_id` is the new run's id), starts the run in the background; 404 unknown project; 422 empty message; 409 if a run is already active for the project |
| `GET /runs/{run_id}` | `{ run_id, project_id, status: "running"\|"completed"\|"failed"\|"cancelled"\|"budget_exceeded", events: [AgentEvent] }` — `events` is the full ordered array |
| `GET /runs/{run_id}/events?after=<seq>` | `text/event-stream`. Each stored event with `seq > after` (also honours `Last-Event-ID`) is sent first, then live events; one SSE message per event: `id: <seq>`, `event: agent_event`, `data: <AgentEvent JSON>`. Stream ends after `run.finished`. Late subscribers to a finished run get the full replay then the stream closes. |
| `POST /runs/{run_id}/cancel` | 202; the run ends with `run.finished.status = "cancelled"`; 404 unknown; no-op 200 if already finished |

Events are persisted in an append-only table before being published; replay from the store is the only source of truth
(no re-running the agent).

## Agent loop contract (`src/agent/`)

```
run_agent(*, run_id, project_id, user_message, provider, tools, project, emit, budget, cancelled) -> RunResult
make_runner(provider_factory, tools, budget) -> AgentRunner      # AgentRunner = Callable[[RunContext], Awaitable[None]]
```
- Terminal ownership: the runner owns `run.finished` in the normal path, including when its task is cancelled by the backend.
  The backend appends `run.finished` and closes open steps ONLY IF no `run.finished` is stored yet (never appends after one).
  If the runner raises, the backend writes `run.finished(failed, error=<exception class name>)`; the message text is never stored.
- The backend owns `RunContext{run_id, project_id, user_message, emit, cancelled(), project: ProjectHandle}` and
  `ProjectHandle{current_revision(), allocate_part_id(), commit_revision(summary, parts) -> Revision}`. `make_runner` wraps
  `ctx.project` in `HandleProjectState` (a `ProjectState` port implementation, structural typing, no import from `src/api`) and
  calls `run_agent` with `ctx.emit` / `ctx.cancelled`.
- `emit(event_type, payload)` is injected by the backend; the loop never touches HTTP or sqlite. The loop does NOT emit
  `run.started` (the backend does); it emits everything after it, ending with exactly one `run.finished`. If the runner exits
  without `run.finished`, the backend closes open steps and appends `run.finished(failed)` (or `cancelled` after a cancel) — guarded as above.
- `provider.complete(messages, tool_specs, on_text=None) -> AssistantTurn { text: str, tool_calls: [{id, name, input}], usage }`;
  `on_text(chunk)` feeds `assistant.delta`.
- The loop owns ids: `step-<n>` for steps, `msg-<n>` for assistant messages, deterministic per run. The `ProjectState` port
  allocates part ids and revision numbers.
- One `assistant.message` per model turn with non-empty text; the backend stores one assistant `Message` per `assistant.message`.
- Budget: `max_iterations` (default 8), `max_tool_calls` (default 40); exceeding ends the run with `budget_exceeded`. Tool errors
  become `step.finished(status="error")` and are fed back to the model; unknown tool name and invalid input are tool errors, not crashes.
- Tool call: `step.started` → execute → `step.finished`; a successful mutation additionally emits `revision.created`.
- Cancellation is checked between iterations and before each tool call.
- Chat history of earlier runs is not replayed to the model in this slice; follow-up messages see the project through `get_project_summary`.
- Secrets (API keys) never appear in events, messages or logs; a provider failure is reported as the exception class name only.
- The provider is constructed lazily inside the runner at run time, not at app startup. `ProviderUnavailable` (e.g. no
  `ANTHROPIC_API_KEY`) is caught by the runner and ends the run with `run.finished(failed, error="ProviderUnavailable")`; the app
  itself always starts.
- Default composition: `src/app.py::create_default_app()` reads `TIMBER_PROVIDER` (default `scripted`), `TIMBER_MODEL`, `TIMBER_DB`
  (default `data/timber.db`), `ANTHROPIC_API_KEY`; run with `uv run uvicorn src.app:create_default_app --factory`.

## Web app contract (`web/`)

Implements `docs/design/v2-ui-reference.md` screens 17 (main view), 18 (step detail drawer) and 28 (in-chat states) only,
with tokens from `design-system/MASTER.md`. Chat 440 px on the left, live 3D viewport (rest), 56 px top bar. A "Run #N" card
renders `step.*` events as log lines (`name` + short result + duration; failures stay expanded; status = icon + label, never colour
alone); clicking a line opens the drawer (input, output, error, raw event JSON). Chat transcript: user text comes from stored user Messages; assistant text comes ONLY from run events
(`assistant.delta`/`assistant.message` folded by the reducer), never from stored assistant Messages (those stay in the API for
history only). Each user message with a `run_id` is followed by that run's card. "Run #N" is the 1-based index in
`GET /projects/{id}/runs`. On load the app fetches messages, the runs list and `GET /runs/{id}` per run, and resumes streaming
for any run that is still `running`. The user message is appended to the chat when `POST /runs` returns 202; on 409/404/422/network
error nothing is appended and the error is shown. Viewport renders the current revision's parts as
boxes and updates on `revision.created`. Selecting a part prefixes the message text with `@P-001 ` (no separate request field in this slice). Sending a message while connected uses `POST /runs` then `EventSource`/fetch-SSE with
resume from the last `seq`. In-chat states: no key (`/config.has_key=false`; scripted always reports `true`), lost connection (stream dropped before `run.finished`;
"Retry now" re-subscribes with `after=<last seq>`, "Stay offline" dismisses), budget reached (`run.finished.status=budget_exceeded`). All strings via i18n (EN).
Not in this slice: Assembly/Analysis tabs, Trace, History/Compare, References, Requirements, Replay, Parts list panel, auth.

## Slice 2 additions (specs approved by the user; implementation pending)

Everything above stays valid. These three changes (`add-geometry-kernel`, `add-verification-gate`, `add-verdict-ui`) add no event type and change no existing schema.

- **Geometry** (`add-geometry-kernel`): `src/geometry/` holds the kernel port (`GeometryKernel.build(parts) -> BuiltModel`: `measure`, `common_volume_mm3`, `distance_mm`, `mesh`) and a **CadQuery**
  adapter (the user's choice; world axes rotation Z, then Y, then X). World space is millimetres, y up, rotation in three.js `XYZ` Euler order, i.e. the same convention as `partToMesh`. New endpoint: `GET /projects/{id}/revisions/{n}/model.glb` →
  `model/gltf-binary` (one node per part named by the part id, metres, y up, flat-shaded, deterministic bytes; `404` unknown, `503` no usable kernel; immutable cache header).
  The web viewport still draws boxes from the parts JSON in this slice.
- **Verification** (`add-verification-gate`): `src/verify/` holds `VerificationReport { revision_id, revision_number, verdict: "PASS"|"REPAIR"|"INCONCLUSIVE", stale, summary, checks[] }` with
  per-check statuses `PASS|FAIL|WARNING|NOT_EVALUATED|INCONCLUSIVE|STALE`. A report travels as the `output` of a step named `verify_design`: `kind="check"` when the harness runs it
  (completion gate), `kind="tool"` when the agent calls the `verify_design` tool. `output.summary` is a one-line text, which the run card already shows.
  New endpoint: `GET /projects/{id}/verification` → `{ revision_number|null, report|null, stale }`, derived from stored events and marked stale when the report's revision is not the current one.
- **Agent loop**: `run_agent(..., gate: CompletionGate | None = None)`. When the model ends a turn after the run created a revision, the gate runs as a `kind="check"` step; `REPAIR` feeds the findings back
  as a user message (default 2 repair rounds, inside the normal iteration budget); `run.finished.status` stays `completed` (an unverified design is not a failed run). `ProjectState` gains `current_revision()`.
- **Composition**: `create_default_app()` also reads `TIMBER_VERIFY` (`off` disables the gate) and `TIMBER_WARMUP` (`off` skips the background kernel import).
- **Verdict display** (`add-verdict-ui`, web only): the web reads a report from the `output` of a finished `verify_design` step (`name === "verify_design"`, `status ok`, output validates as
  `{ revision_id, revision_number, verdict, stale, summary, checks[{ check_id, status, required, message, part_ids, details }] }`; `details` is ignored). Step lines and the drawer show that
  report as it was when the step ran (history, never relabelled). The top-bar chip uses `GET /projects/{id}/verification` (`{ revision_number|null, report|null, stale }`), re-read when the
  current revision number changes and when a run ends; `stale: true` means verdict `INCONCLUSIVE` with every check `STALE`, so the chip shows "Stale" plus the report's own revision struck
  through. Labels: Pass / Needs repair / Inconclusive / Stale / Not verified, each with its own shape icon (never colour alone).

## UI v2 additions: phases, decisions, revision links (`add-run-phases-and-decisions`)

Additive; supersedes "`phase` is a free string; this slice's loop uses `null`" above. Events stored before this change (no new fields) stay valid; readers treat a missing field as `null`.

- `step.started.phase`: `"understand" | "plan" | "design" | "verify" | "diagnose" | "redesign" | "verify_again" | null`, set by the loop from its own state (never by the model). Before a repair round: tool with a phase hint -> the hint (`get_project_summary` = `understand`, `verify_design` = `verify`), other tools -> `design`, the completion gate -> `verify`. In a repair round (after the gate returned REPAIR): hint `understand` -> `diagnose`, hint `verify` and the gate -> `verify_again`, other tools -> `redesign`. `plan` is reserved for `kind: "plan"` steps.
- `step.started.decision_id: string | null` (default `null`): links the step to the `decision.recorded` of its model turn.
- New event `decision.recorded { decision_id: "dec-<n>", text }`: the model's own text of a turn that also calls tools, stored once per turn and emitted before that turn's first `step.started`. Never regenerated; a turn without text records none.
- `step.finished.revision_id: string | null` (default `null`): the revision the step created (mutating tool; same id as the following `revision.created`) or checked (completion gate).
- Event types are now eight: the seven above plus `decision.recorded`. Web: `RunView.decisions`, `StepView.{decisionId, revisionId}`; the run card groups by `phase` and falls back (`check` -> verify, else design) when it is null.

## M2 additions: requirements, references, settings (changes `add-requirements`, `add-references`, `add-settings-byok`)

No event type and no existing schema changes. New HTTP surface (prefix `/api`) and entities:

- **Requirements** (`REQUIREMENTS-001..006`): `Requirement { id: "REQ-001", text, priority: "must"|"should"|"could", source: "user"|"inferred"|"reference", status: "confirmed"|"proposed", created_at, updated_at }`, served with `changed_since_revision: bool`.
  `GET|POST /projects/{id}/requirements`, `PATCH|DELETE /projects/{id}/requirements/{REQ}`, `POST .../{REQ}/confirm`. Agent tools `add_requirement`, `update_requirement`, `get_requirements` (they create no revision). `CheckResult.requirement_ids: [REQ-xxx]` (default `[]`):
  `GET /projects/{id}/verification` returns a check as `STALE` (message names the id; verdict recomputed) when a requirement it depends on was edited or removed after the check ran. Stored events are never rewritten.
- **References** (`REFERENCES-001..008`): `Reference { id: "REF-001", kind: "url"|"image", url, filename, media_type, use_for: "style"|"dimensions"|"material"|"other", status: "fetched"|"blocked"|"failed", blocked_reason, untrusted: true, facts: [{label,value}], interpretation: {text, confidence 0..1}|null, created_at }`.
  Facts are written by the harness only, the interpretation by the agent tool only. `GET|POST /projects/{id}/references` (`{url, use_for}`; a refused link is stored as `blocked` with a reason), `POST .../references/image` (`{filename, media_type, data_base64, use_for}`, 5 MiB, PNG/JPEG/WebP), `GET|DELETE .../references/{REF}`, `GET .../references/{REF}/image`.
  Fetch rules: http/https, ports 80/443, every resolved address public, connection pinned to the validated address, ≤3 redirects each re-validated, 10 s, 1 MiB, text/html|text/plain|PNG|JPEG|WebP. Agent tools `list_references`, `get_reference` (content quoted between `<<<UNTRUSTED_REFERENCE_DATA` / `UNTRUSTED_REFERENCE_DATA>>>`; images as an opaque `image_token`), `set_reference_interpretation`.
- **Settings** (`SETTINGS-001..009`): `GET|PATCH /settings`, `PUT|DELETE /settings/keys/{provider}` (key kept in process memory only), `POST /settings/test`, `GET /settings/models`, `POST /settings/budget/raise`, `POST /projects/{id}/approvals`.
  `GET /config` is now a superset: `{ provider, has_key, model, key_storage: "memory"|"environment"|null, autonomy, limits: {max_iterations, max_tool_calls}, capabilities: {live_agent, byok, custom_code} }`.
  Environment: `TIMBER_LIVE_AGENT` (on), `TIMBER_BYOK` (on), `TIMBER_CUSTOM_CODE` (off). Autonomy `ask` makes mutating tools fail with `approval_required:` until the user approves one run.

## M3 additions: revisions, locks, furniture tools, question card (specs `add-revision-history-api`, `add-revision-popover`, `add-part-lock`, `add-furniture-tools`)

No event type and no event schema change. New HTTP endpoints (prefix `/api`):

| Method + path | Behaviour |
|---|---|
| `POST /projects/{id}/revisions/{n}/restore` | 201 `Revision`: a **new** revision copying revision `n`'s parts, `run_id` null, `summary = "Restored from Rev.NN"`; nothing is deleted or rewritten; 404 unknown, 409 while a run is active |
| `GET /projects/{id}/revisions/{a}/diff/{b}` | `{ from, to, added: [part_id], removed: [part_id], modified: [{ part_id, fields: [str] }], requirements_preserved: null }` (the count is filled when requirements exist, Phase 5.2); added/removed swap when `a` and `b` swap |
| `GET /projects/{id}/revisions/{n}/verification` | `{ revision_number, report: VerificationReport\|null, stale: false }`: the newest valid `verify_design` output bound to revision `n`; `null` for a never-verified revision (for example a restored one) |
| `POST /projects/{id}/parts/{part_id}/lock` `{ locked: bool }` | 200 `Revision`: a new revision (`Lock P-003` / `Unlock P-003`) with the flag flipped, or the current revision when nothing changes; 404 unknown project/part, 409 while a run is active |
| `POST /runs/{run_id}/answer` `{ answer }` | 202; delivers the answer (1 to 2000 characters) to the `ask_user` question the run waits on; 404 unknown run, 409 nothing waits, 422 blank/too long |

Domain additions (`Part`): `locked: bool = false` (user-set; the harness raises `PartLocked` for any agent mutation, which reaches the model as a tool error and creates no revision),
`kind: "box"|"cylinder"|"tapered_leg"` (cylinder: axis y, `size_mm = [d, h, d]`; tapered leg narrows towards the floor), `taper_ratio: 0.1..1 = 1` (tapered_leg only), `joints: [Joint]`.
`Joint { id: "J-001", kind: "tenon"|"dovetail"|"dowel"|"screw", role: "tenon"|"mortise"|"hole", with_part, position_mm, axis: "x"|"y"|"z", width_mm, thickness_mm|null, length_mm, glue: bool = false }` is stored on **both** joined parts (same id).
Older stored revisions without these fields read back with the defaults.

Agent tools added: `move_part`, `resize_part`, `rename_part`, `set_material`, `duplicate_part`, `add_joint`, `ask_user`. Each successful mutating call creates exactly one revision.
`ask_user` has no dedicated event: its step has `kind: "ask"` (name `ask_user`) and carries `input { question, options[] }` while it runs and `output { answer }` when finished; the web shows a question card while that step is `running`.

Readiness gate (`add-readiness-gate`, READINESS-001 to 005): `assess_readiness { furniture_type?, overall_size_mm?, missing[] }` returns `{ ready, missing[] }` (after a skip: `ready: true`, `assumed[]`); until the run is ready `set_plan` and the mutating tools fail with `readiness_required`.
`ask_user` also takes `preview: [NewPart]` (max 20): it is part of the step `input`, the web draws it as ghost parts while the step is `running`, and nothing is created. The answer text `__skip__` (the "Propose it yourself" button) marks the run skipped: `ask_user` returns `{ answer: "skipped", instruction }` and the gate opens for that run. No new event or endpoint.

Verification report: checks are now `schema_validity`, `geometry_validity`, `part_interference`, `connectivity`, `joint_validity` (required), `fastening` (required: every touching pair needs a joint, and every joint is a `joint:<id>` node in the GLB), `external_dimensions` (required only when `VerifyConfig.dimension_targets` is set,
otherwise `NOT_EVALUATED`), `stock_fit` (WARNING at most), `tool_access` (WARNING at most), `structural_analysis` (`NOT_EVALUATED`). `joint_fit` no longer exists.
