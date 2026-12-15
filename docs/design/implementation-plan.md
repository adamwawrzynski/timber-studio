# Timber Studio — UI v2 implementation plan

Progress tracker for implementing the design and functionality described in `docs/design/`.
Tick a box (`- [x]`) when the item is merged **and** its acceptance check passes.

- **Sources:** `v2-ui-reference.md` (layout, screens 17–28, wins on conflict), `ux-spec.md` (flows, microcopy, accessibility, milestones), `event-contract.md` (backend ⇄ agent ⇄ web contract), `design-system/MASTER.md` (tokens), mockups in `docs/design/mockups-v2/`.
- **Status snapshot:** 2026-12-15, based on `main` at `44ad640`.
- **Process:** each phase = one or more OpenSpec changes (`openspec/changes/<name>`), TDD, `uv run pre-commit run --all-files` and `pnpm test` green before ticking. Update `event-contract.md` in the same PR as any schema change.
- **Rules that apply to every task (do not re-tick, just do not break):** statuses are icon + label + colour, never colour alone; all strings via `web/src/i18n/en.ts`; visible focus, touch targets ≥ 44 px, SVG icons only; `prefers-reduced-motion` respected; no permanent panels beyond chat + viewport; no emoji; no hex outside `tokens.css` (`noHex.test.ts`).

---

## 0. What already exists (baseline — verified in the repo)

### Backend / agent
- [x] Domain schemas, append-only event log with gap-free `seq`, SQLite store (`src/domain`, `src/store`)
- [x] HTTP API: health, config, projects (list/create/get), messages, runs (start/get/list/cancel), SSE with replay + resume, revisions (list/get)
- [x] Hand-written agent loop with budgets, cancellation, tool-error-as-observation (`src/agent/loop.py`)
- [x] Providers: Scripted, Anthropic, OpenAI; system prompt; `.env` config; no implicit mock provider
- [x] Demo tools: `add_part`, `remove_part`, `get_project_summary`
- [x] Geometry kernel port + CadQuery adapter, deterministic GLB export, `GET /projects/{id}/revisions/{n}/model.glb` (GLB node name = `part_id`)
- [x] Verification gate: `schema_validity`, `geometry_validity`, `part_interference`, `connectivity`; others reported as `NOT_EVALUATED`; staleness; `verify_design` tool; completion gate with repair rounds; `GET /projects/{id}/verification`

### Web
- [x] App shell: 56 px top bar, 440 px chat, viewport; design tokens; i18n scaffolding (EN)
- [x] Chat: welcome block + examples, composer with `@P-xxx` context chip, user/assistant messages, Run #N card (phases collapsed, step lines, status badge), step detail drawer (input / output / error / raw)
- [x] In-chat states: no key, connection lost / reconnecting, budget reached
- [x] SSE client with resume, run reducer, project bootstrap, project switcher (`ProjectMenu`)
- [x] Viewport: boxes from parts JSON, orbit, part selection + selection card ("Ask about this"), revision cross-fade, reduced motion
- [x] Verification display: verdict pill, checks list, top-bar chip (Pass / Needs repair / Inconclusive / Stale / Not verified)
- [x] Top bar tabs Design | Assembly | Analysis rendered, the last two disabled

### Known gaps vs the design (this plan closes them)
Viewport draws boxes, not the GLB; no toolbar / view controls / exploded slider; no popover behind the revision chip; no `⋯` menu, Export, Trace, History/Compare, Restore, Requirements, References, Parts list, Lock, Replay, Settings, start screen; step events carry no `phase` / `decision_id` / `revision_id`; the agent has only three demo tools; Assembly and Analysis do not exist.

---

## Phase 1 — Event schema and GLB viewport foundations (M1 completion)

Everything later (Trace, Replay, diff, selection) depends on these two. Do them first.

### 1.1 Event schema for the agent log and Trace
Spec: `v2-ui-reference.md` "Implementation requirements"; `event-contract.md` (`step.started`, `revision.created`).
- [x] Add to `step.started`: `phase` (one of `understand|plan|design|verify|diagnose|redesign|verify_again`, nullable), `decision_id` (nullable); add `revision_id` to `step.finished` when a step created or checked a revision
- [x] Agent loop emits real phases (derive from the loop state: first turn = understand/plan, tool turns = design, gate = verify, repair round = diagnose → redesign → verify_again)
- [x] Record the agent's "why" for each tool call (model text before the tool call) as a `decision` object linked by `decision_id` (stored in the event, not re-generated)
- [x] Emit `kind` = `skill` / `code` / `plan` / `ask` where the loop can (at least `check` and `tool` today; keep the rest reserved but handled by the UI)
- [x] Update `event-contract.md`, backend-api and agent-loop OpenSpec specs, web fixtures
- **Acceptance:** replaying a stored run reproduces phase grouping and decision links with no agent call; old stored runs (without the new fields) still render.

### 1.2 GLB-driven viewport (proof of concept, risk from `final-plan.md` §28)
- [x] PoC: load `model.glb` for the current revision with drei `useGLTF`, map node name → `part_id`, selection by node (click, hover outline) — keep the boxes renderer as fallback when the endpoint returns 503
- [x] Selection, hover (`--hover`), selected (`--sel`) styling per MASTER §"3D viewport"
- [x] Revision cross-fade works with GLB (reuse `useRevisionTransition`)
- [x] Cache by `(project, revision number)`; GLB is immutable
- **Acceptance:** click on a part selects the same `P-xxx` as the parts JSON; no regression in `selection.test.tsx`; 503 falls back to boxes without an error callout.

---

## Phase 2 — Main view completion (screen 17)

Spec: `v2-ui-reference.md` "Main view layout (17)".

### 2.1 Viewport tools
- [x] Floating toolbar: Select / Orbit / Pan / Fit / Measure (Measure can show distance between two picked points, using mm from the model)
- [x] Right-hand controls: view cube, zoom in/out, parts-list toggle, appearance toggle *(view cube = six-face button group, not a rotating 3D gizmo; parts-list toggle renders once Phase 5.1 passes a handler; appearance = shaded/wireframe)*
- [x] **Assembled ↔ Exploded slider** at the bottom (explosion along per-part vectors computed from the assembly centre; step instead of animate under reduced motion)
- [x] Selected-part card extended: name, ID, material, dimensions, "Ask about this", **Isolate**, **Lock** *(Lock is a slot: the button appears when Phase 5.1 supplies `onToggleLock` / `lockedIds`)*
- [x] Controls hint (drag = orbit, right-drag = pan, scroll = zoom, double-click = focus) and double-click focus
- [x] Keyboard equivalents for toolbar actions; shortcut set from `ux-spec.md` §10 (`V` `F` `I` `H` `L` `1–6` `Esc` `?`) with a help overlay that can be disabled
- **Acceptance:** every pointer action has a keyboard path; exploded slider at 0 equals the assembled view exactly.

### 2.2 Chat header and run controls
- [x] Chat header with autonomy mode label (Agentic); the control is read-only until Phase 8 adds Settings
- [x] "Related" strip (shared project memory): shows requirement/reference counts and opens the panels from Phase 5 (hidden until those exist) *(`Chat` takes an optional `related` prop; the app passes none yet)*
- [x] Stop button while a run is active (calls `POST /runs/{id}/cancel`) with `aria-live` status; verify it exists as a visible control, add if not
- [x] Run card: icon legend and "View trace" link in the footer; completed phases collapse to one line (status, icons of used line types, one-sentence summary); failures and the current phase stay expanded
- [x] Line-type icons for skill / tool / code / check / plan / ask
- [x] After a run, show the agent's short summary; "Verified" appears only if the gate said so; explicit line when strength analysis was not run
- **Acceptance:** `RunCard` tests cover collapse/expand rules and the "Verified" honesty rule.

### 2.3 Step drawer (screen 18)
- [x] "Why" section from the recorded decision (Phase 1.1)
- [x] Code / diff section (for `code` steps), raw section, skill excerpt (for `skill` steps)
- [x] Shortcuts: "Show in 3D" (selects the first of `parts_changed` / referenced parts that exists), "Open in Trace", "Run Inspector" (the last two render once Phase 4 passes handlers; "View trace" in the run-card footer likewise)
- **Acceptance:** drawer for a run without decisions degrades gracefully (section hidden, not empty).

---

## Phase 3 — Revisions, checks popover, History and Compare (screens 23, 25)

### 3.1 Backend
- [x] `POST /projects/{id}/revisions/{n}/restore` → creates a **new** revision copying the parts of `n`, `summary = "Restored from Rev.NN"`, emits an event (or a store-level record) so history shows why
- [x] `GET /projects/{id}/revisions/{a}/diff/{b}` → `{ added: [part_id], removed: [part_id], modified: [{part_id, fields}] , requirements_preserved }` (requirements count filled in Phase 5)
- [x] Verification report per revision (not only latest) via `GET /projects/{id}/revisions/{n}/verification`, derived from stored events
- [x] A failed revision stays in history; add tests that restore never deletes
- **Acceptance:** restore → revision count +1, original untouched; diff is symmetric in added/removed.

### 3.2 Revision / checks popover (23)
- [x] Turn the top-bar chip into the button `Rev.06 ✓ 3 of 4 checks` (shape icon + label + count)
- [x] Popover: checks list (six statuses), revisions list with **Compare** and **Restore**, "Open full history" link _(the "Open full history" link renders only when `onOpenHistory` is supplied; wired in 3.3)_
- [x] Focus trap, `Esc` closes, returns focus to the button
- **Acceptance:** all six statuses visible with distinct shapes in a fixture-driven test.

### 3.3 History + Compare panel (25)
- [x] Panel replaces the chat with "← Back to chat"; viewport stays live
- [x] Revision list with status, summary, run link; pick A and B
- [x] 3D overlay of A↔B; Added / Removed / Modified differ by **outline pattern** (solid / dashed / dotted) plus colour (`--diff-*` tokens)
- [x] "What changed" card + verification result + number of preserved requirements
- [x] Restore from the panel; "Side by side" mode is not drawn in the mockups — decision: **left out**, the 3D overlay covers it
- **Acceptance:** colour-blind check — diff is distinguishable in grayscale.

---

## Phase 4 — `⋯` menu, Trace, Run Inspector (screens 19, 23)

### 4.1 Menu and Export
- [x] `⋯` menu: Trace and audit log, Run Inspector, Compare revisions, Requirements, References, Parts list, Shortcuts, Settings (items for unbuilt features are hidden, not disabled)
- [x] **Export** button: GLB now (from the existing endpoint); STEP/BREP and documents hidden until their backend exists (`ux-spec.md` Flow H); export from an unverified revision carries a "Concept — not fully verified" header/name suffix
- **Acceptance:** menu operable by keyboard; no dead items.

### 4.2 Trace view
- [x] Single view built **only from the event log of the specific run** (no static diagram)
- [x] Swimlanes: You · Agent decisions · Tools · Skills · Verification gate · Project revisions
- [x] Entry points: `⋯` menu, run-card "View trace", drawer "Open in Trace"; selecting an event opens the drawer; revision events link to History
- [x] Text equivalent (list) for screen readers
- **Acceptance:** trace of the same run renders identically live and after reload.

### 4.3 Run Inspector (Developer level)
- [x] Event tree (left) + detail (right: I/O in mono, collapse large JSON, copy ID), filter All / Model / Tools / Errors
- [x] Cost and token totals from `run.finished.usage`; per-step latency
- [x] Redaction: secret-looking fields shown as "redacted" with a padlock; test that API keys never reach the UI
- **Acceptance:** keys never appear in rendered DOM in a fixture containing a key-like string.

---

## Phase 5 — Requirements, References, Parts, Lock (screens 22, 24, 26)

These introduce the persistent project entities from `final-plan.md`. Each needs backend model + tools + UI.

### 5.1 Parts list and Lock (26)
- [x] Parts panel (accessible equivalent of the 3D scene): keyboard navigation, visibility toggle, lock toggle, status, selection synchronised with 3D
- [x] `locked` flag on `Part` (domain schema + store migration); harness rejects tool mutations of locked parts with a clear tool error (harness-enforced, not prompt-enforced)
- [x] Lock rendering in viewport (padlock + dashed outline, `--lock`); composer suggestion "Lock shelf positions? [Lock] [No]" (Flow C) _(dashed outline + padlock not yet checked in a browser; lock suggestion detects English keep-phrases + `@P-xxx`)_
- **Acceptance:** an agent call to move a locked part fails with a tool error and creates no revision.

### 5.2 Requirements (22)
- [x] Backend: `Requirement { id: "REQ-001", text, priority, source: user|inferred|reference, status: confirmed|proposed, created/updated }`, CRUD endpoints, store table
- [x] Agent tools: `add_requirement`, `update_requirement`; inferred requirements are created as `proposed`
- [x] Panel replaces the chat: priority, source, status; **Confirm / Remove** for inferred ones; edit text _(opened from top-bar buttons until the Phase 4 `⋯` menu exists)_
- [x] Editing a requirement marks dependent checks `STALE` (needs check ↔ requirement dependency in `VerificationReport`) and records why the next revision was created _(done as a read-time hook in `GET /verification` via `CheckResult.requirement_ids`; no built-in check sets `requirement_ids` yet — the Phase 6 dimension/requirement check must; the "why" of the next revision is carried by the prompt rule to name `REQ-xxx` ids in the revision summary and `changed_since_revision`)_
- [x] Requirement chips in chat after the first message (Flow A); toast "3 requirements preserved · 1 updated"
- **Acceptance:** edit REQ → report becomes stale with the requirement ID in the reason; unrelated checks stay PASS.

### 5.3 References (24)
- [x] Backend: `Reference` entity (url or uploaded image, "use for" tag), stored **facts** separate from the agent's **interpretation** (with confidence)
- [x] URL fetch with SSRF protection (block private ranges, redirects re-validated), size/type limits, timeout; content stored and marked untrusted; prompt-injection handling (content passed to the model as quoted data)
- [x] Image upload (size/type limits) and vision input for providers that support it
- [x] Panel replaces the chat: facts vs interpretation, confidence, blocked link shows reason + alternative (screenshot)
- **Acceptance:** requests to `127.0.0.1`, `169.254.169.254`, `file://` and a redirect to a private IP are refused with a user-visible reason.

---

## Phase 6 — Real design tools and verification depth

The UI is only as honest as what the agent can build and check. The agent still only has box primitives.

- [x] Furniture-oriented tools on top of the kernel: `move_part`, `resize_part`, `rename_part`, `set_material`, `duplicate_part` (pattern), `add_joint` (tenon/mortise, dowel, screw as semantic joints; geometry from kernel)
- [x] Part kinds beyond `box` (cylinder, tapered leg) through the kernel; GLB and viewport support
- [x] New deterministic checks replacing `NOT_EVALUATED`: tool-access (hand-tool buildability), joint validity, dimension/requirement conformance, stock-size fit _(dimension conformance evaluates `VerifyConfig.dimension_targets`; stays `NOT_EVALUATED` until Requirements exist, M2)_
- [ ] Optional: sandboxed code-execution step (`kind: "code"`) — only after the sandbox design is agreed (`final-plan.md` §10); public-demo capability flag hides it
- [x] Question card (`kind: "ask"`): agent asks a blocking question, user answers in a card (Repair screen in v1 canvas); run waits without burning budget _(step named `ask_user`; `kind` stays `tool` until M1 maps it)_
- **Acceptance:** the §26 showcase scenario (plant stand: collision found → repair → pass) runs end-to-end with a real provider.

---

## Phase 7 — Replay (screen 27) and start screen

### 7.1 Replay
- [ ] Recorded-run bundle format (events + GLB per revision + verification reports), export command from a finished run
- [ ] Player replaces the composer: play/pause, previous/next event, speed 1×/2×/4×, scrubber with markers (failure, repair, re-pass), "skip to next event"
- [ ] Banner "No AI is running"; action "Fork to try it yourself" (no key → callout with Add key / README)
- [ ] State shown is **at that moment** (viewport revision, checks), never the final state; works with no backend (static hosting)
- **Acceptance:** a bundled demo plays with the backend stopped.

### 7.2 Start screen (v1 `Start`, `ux-spec.md` §3)
- [ ] Hero prompt field, optional helper chips (Height / Material / My tools / Level) that insert text and create initial requirements
- [ ] "Watch a real run" thumbnails with one-line outcome; "Your projects" list (hidden when empty); loading skeleton; static fallback on error
- [ ] Empty-project state in the v2 layout (listed as not drawn — design it, then record here)
- **Acceptance:** no mandatory fields; no key → callout offers Add key / Watch a recorded run.

---

## Phase 8 — Settings (BYOK), autonomy, cost control

- [x] Settings panel: provider, model (capability notes: vision, tool calling), API key, budget per run (with cost estimate), autonomy, detail level, connection test
- [x] Key handling: stored only where the implementation really stores it; show "never saved on our servers" **only if true**; invalid key → inline error at the field, run does not start
- [x] Autonomy modes (Agentic / Ask before changes) enforced by the harness _(ask mode blocks mutating tools until the user approves one run; extend `MUTATING_TOOLS` in `src/settings/autonomy.py` for new mutating tools)_
- [x] Budget meter in the chat header; budget-reached callout actions "Raise limit" / "Stop here" wired to the backend _(meter shows tool calls used/limit under the latest run card, not in a header: Phase 2.2 owns the header; "Raise limit" calls `POST /settings/budget/raise`; "Stop here" stays a client-side dismissal because the run has already ended)_
- [x] Capability flags (`live_agent`, `byok`, `custom_code`) from `/config`; UI hides or explains features per flag
- **Acceptance:** key never appears in events, logs or responses (extend `AGENT-LOOP-010` tests).

---

## Phase 9 — Tabs: Assembly and Analysis (screens 20, 21; M5+)

Per v2 reference these are later milestones; tabs stay disabled until each is built.

### 9.1 Per-tab chats (prerequisite)
- [ ] Thread id on messages/runs (`thread: design|assembly|analysis`), shared project memory, part selection carried across tabs
- [ ] Tab switching preserves each thread's scroll and draft

### 9.2 Assembly
- [x] Assembly-sequence model + deterministic motion/collision check (kernel); INCONCLUSIVE wording "not proven within the supported motion model"
- [x] Step scrubber with per-step status (play / prev / next), step card (what moves, tools, what was actually proven); steps jump under reduced motion _(add-assembly-tab: plan derived on read, straight-line slide along one axis, shared chat; no agent tool or gate check yet; boxes-only viewport while the tab is open)_

### 9.3 Analysis
- [ ] Simplified beam/deflection solver tool; result painted on the part with a single-hue legend; results card
- [ ] Permanent disclaimer "Simplified analysis… Not a certified load rating"
- [ ] Strength check added to the gate (`NOT_EVALUATED` until run)

### 9.4 Manufacturing (not drawn in v2)
- [ ] BOM table (real `<table>`), cutting plan, tools-you-have vs required; export CSV/PDF; design it first, record decision here

---

## Phase 10 — Cross-cutting quality

- [ ] Accessibility pass against `ux-spec.md` §10 checklist (tab order, `aria-live` for progress / `role="alert"` for FAIL, labels, reflow at 768 / 1024 / 1440, no horizontal scroll ≥ 768)
- [ ] Contrast and no-colour-only audit on all new components (`tokens.test.ts` extended)
- [ ] Browser verification of mockup parity per screen (mockups were never checked in a browser; note deviations)
- [ ] Event-log compatibility test: fixtures of every past schema version replay without error
- [ ] Performance budget: first model visible after prompt in "a dozen seconds" (M1 criterion); GLB load without layout jump
- [ ] `docs/design/event-contract.md`, OpenSpec specs and `architecture.md` diagrams regenerated after each phase
- [ ] Deployment: Docker image, Cloud Run config, Postgres option behind the store port (from `final-plan.md`; only when a public demo is wanted)

---

## Suggested order and milestones

| Milestone | Phases | "Done" means |
|---|---|---|
| **M1 Vertical slice (finish)** | 1, 2 | GLB model in viewport, full main view, agent log with real phases and decisions |
| **M3 Harness & verification (UI side)** | 3.2, 5.1, 6 (tools + checks, ask card) | FAIL visible in viewport and panel, lock works, repair loop on real tools |
| **M4 Auditable showcase** | 3, 4, 7 | Restore/Compare, Trace, Run Inspector, Replay of the §26 scenario without a backend |
| **M2 Stateful multimodal** | 5.2, 5.3, 8 | Requirements and References persist across messages, BYOK works |
| **M5+** | 9 | Assembly, Analysis, Manufacturing |

Order inside a milestone: backend contract → fixtures → UI. Phases 3, 4 and 5 can run in parallel after Phase 1 if each touches disjoint files (backend routes vs. `web/src/<feature>/`).

## Open decisions to record here when made

- [x] Compare "Side by side" mode — skipped (overlay only), decided 2026-12-15
- [ ] Detail levels (Basic / Advanced / Developer) as a global switch, or Basic + Developer only (`ux-spec.md` §13 Q2)
- [ ] PL language after MVP; dark mode after M4 (`ux-spec.md` §13 Q3–Q4)
- [ ] CadQuery vs build123d — CadQuery chosen; revisit only if joinery geometry proves awkward
- [ ] Sandbox approach for agent-written code (Phase 6)
