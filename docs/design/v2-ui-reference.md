# Timber Studio — UI v2: implementation reference

**This is the current UI layout.** It supersedes the workspace layout in `ux-spec.md` §4–5 (rail, permanent inspector, revision timeline, status bar). The remaining parts of `ux-spec.md` (personas, flows, microcopy, accessibility, milestones) still apply.

## Visualization (source of truth for look and feel)

- Canvas with all screens: https://claude.ai/artifact/TQoQzz2PENGQMCBDM13mfy
  - The link is private to its owner. If it does not open, use the copy in the repo (below).
  - Current version: the "Part 3" column, screens 17–28. The "Part 1–2" columns show the old v1 layout.
- Copy in the repo: `docs/design/mockups-v2/V2*.dc.html` (one file per screen; HTML + inline CSS + SVG; 1440×900). Read them as a reference for layout, colors and copy, not as code to port. They do not render correctly on their own outside the canvas environment, but the structure and styles are readable.
- Tokens, colors, typography: `design-system/MASTER.md`.
- Numbers in the mockups (durations, mass, deflection, cost) are sample values, and ranges in `[ ]` are placeholders.

## Guiding principle

Two things are always on screen: the **chat** (left, 440 px) and the **live 3D model** (the rest). Everything else is hidden and opens on demand. Do not add permanent panels.

## Screen map

| # | File | What it shows |
|---|---|---|
| 17 | `V2Design` | Main view: chat with agent log + 3D model |
| 18 | `V2Detail` | Step detail drawer (opened by clicking a log line) |
| 19 | `V2Trace` | Trace: conversation → agent steps timeline (swimlanes) |
| 20 | `V2Assembly` | Assembly tab with its own chat |
| 21 | `V2Analysis` | Analysis tab with its own chat |
| 22 | `V2Requirements` | Requirements panel (replaces the chat) |
| 23 | `V2Popovers` | Revision/checks button, "⋯" menu, entry points to Trace |
| 24 | `V2References` | References panel (replaces the chat) |
| 25 | `V2History` | Revision history + Compare A↔B |
| 26 | `V2Parts` | Parts list over the exploded model |
| 27 | `V2Replay` | Replay of a recorded run (public demo) |
| 28 | `V2States` | In-chat states: no key, lost connection, budget reached |

Still valid from v1 (in the canvas, Part 1–2): `Start` (start screen), `Settings` (BYOK), `Inspector` (Run Inspector, Developer level), `Manufacturing`, `Repair` (agent question card and the six statuses side by side). `Menus` is replaced by 23.

## Main view layout (17)

- **Top bar (56 px):** logo / project name · tabs **Design | Assembly | Analysis** · revision button `Rev.06 ✓ 3 of 4 checks` · Export · `⋯` menu.
- **Left, chat (440 px):** header with autonomy mode (Agentic), a "Related" strip (shared project memory), message stream, composer. The composer shows a context chip for the selected part (`@P-014`).
- **Right, viewport (the rest):**
  - floating toolbar (Select / Orbit / Pan / Fit / Measure),
  - controls on the right (view cube, zoom, parts list, appearance),
  - **Assembled ↔ Exploded slider** at the bottom (the main way to inspect single parts and the whole piece),
  - small card for the selected part (name, ID, material, dimensions, "Ask about this", Isolate, Lock),
  - controls hint: drag = orbit, right-drag = pan, scroll = zoom, double-click a part = focus.
- **No** permanent inspector, revision timeline, status bar or left rail.

## Agent log in the chat (17, 18)

The agent's answer is an auditable log in the style of Claude Code, inside a "Run #N" card:

- Phases: Understand → Plan → Design → Verify → Diagnose & re-plan → Redesign → Verify again. Each has a status icon (shape + color, never color alone).
- Completed phases collapse into one line (status, icons of the line types used, a one-sentence summary). **Failures and the current phase stay expanded.**
- Line types have their own icons: skill, tool (monospace name), code, check, plan, ask. A line is: `name` + short result + duration.
- Clicking a line opens the **detail drawer (18)**: tool input/output, "Why" (the agent's recorded decision), code/diff, raw, the excerpt of the skill that was used; shortcuts "Show in 3D", "Open in Trace", "Run Inspector".
- Card footer: icon legend and a "View trace" link.
- After a run the agent writes a short summary. The "Verified" label appears only if the gate said so; if strength analysis was not run, say so explicitly.

## Verification and revisions (23, 25)

Hidden behind the `Rev.06 ✓ 3 of 4 checks` button: a popover with the list of checks (six statuses: PASS, FAIL, WARNING, NOT_EVALUATED, INCONCLUSIVE, STALE) and the list of revisions with Compare and Restore; "Open full history" opens screen 25. **Restore always creates a new revision.** A failed revision stays in the history.

## "⋯" menu and Trace (23, 19)

Menu: Trace and audit log, Run Inspector, Compare revisions, Requirements, References, Parts list, shortcuts, Settings. **Trace is available to every user, but not on the first view.** Entry points: the "⋯" menu, the "View trace" link in a run card, "Open in Trace" in the step drawer. Trace is a single view (swimlanes: You · Agent decisions · Tools · Skills · Verification gate · Project revisions), **built from the event log of the specific run**. There is no static agent-loop diagram in the app (it is the same for every run; it may live in the architecture docs instead).

## Tabs and separate chats (20, 21)

Design, Assembly and Analysis are tabs, **each with its own chat thread** and shared project memory (requirements, parts, revisions, references). Part selection carries over between tabs. Analysis is a normal, visible tab.

- Assembly: step scrubber with per-step status (play / prev / next), step card (what moves, tools, **what was actually proven**), honest INCONCLUSIVE wording ("not proven within the supported motion model", not "impossible"). With `prefers-reduced-motion`, steps jump instead of animating.
- Analysis: the result is painted on the part with a legend (single rising hue), a results card, and **always** the disclaimer "Simplified analysis… Not a certified load rating".

## Panels that replace the chat (22, 24, 25, 26)

Requirements, References and History open in place of the chat with a "← Back to chat" link; the viewport stays live.

- Requirements: persistent entities (REQ-xxx) with priority, source and status; requirements inferred by the agent need Confirm/Remove; editing one invalidates dependent checks (STALE).
- References: facts from the source are **separated** from the agent's interpretation (with confidence); a blocked link shows the reason (SSRF) and an alternative; web content is marked as untrusted.
- History/Compare: pick A and B, overlay in 3D, Added/Removed/Modified differ by **outline pattern**, not only by color; a "What changed" card + verification result + number of preserved requirements.
- Parts (26): the parts list is the accessible equivalent of the 3D scene (keyboard, visibility, lock, status), with selection synchronized with 3D.

## Replay (27) and states (28)

- Replay: same layout as live; a player replaces the composer (play/pause, previous/next event, speed, a scrubber with markers: failure, repair, re-pass); banner "No AI is running", action "Fork to try it yourself". Works only from recorded events.
- In-chat states, never as blocking dialogs: no key (Add key / Watch a recorded run), lost connection (resume from the last checkpoint), budget reached (Raise limit / Stop here; work is saved).

## Implementation requirements that follow from the UI

- **GLB node name = `part_id`.** Selection, diff, collisions and focus depend on this mapping (risk from `final-plan.md` §28 — do a proof of concept before M2).
- The agent log and Trace need events with a stable schema: phase, type (skill/tool/code/check/plan/ask), name, input, output, duration, status, `revision_id`, `decision_id`.
- Statuses are always icon (shape) + label + color. Contrast ratios are computed in `design-system/MASTER.md`.
- All strings go through i18n (EN first). Visible focus, touch targets ≥ 44 px, SVG icons only (no emoji).
- Assembly and Analysis are later milestones (M5+); in the MVP the tabs may be hidden or marked as unavailable.

## Known gaps

The mockups were not verified in a browser (minor overlaps are possible). There is no mobile version and no dark mode. Not drawn: Compare in "Side by side" mode, revision picker in the menu, the empty-project state in the v2 layout, Manufacturing in the v2 layout.
