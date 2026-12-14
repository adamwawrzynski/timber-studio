# Timber Studio — UI/UX specification

Basis: `docs/plans/final-plan.md` (§3 user journey, §6 references, §15 gate, §17 history, §18 UI, §21 modes, §24–26 MVP) and the mockup `docs/plans/image.png`.
Tokens, colors, typography, components: `design-system/MASTER.md`.
UI language: English (mockup, public showcase); all strings in an i18n file, PL as a second language after the MVP.

> **Update (v2):** the workspace layout in §4–5 (rail, permanent inspector, revision timeline, status bar) is **superseded** by `docs/design/v2-ui-reference.md` (chat + live 3D model, details hidden, separate chats per tab). The personas, flows, microcopy, accessibility and milestones below still apply. If they conflict, v2 wins.

---

## 0. Summary of decisions

1. **One workspace, three levels of detail.** The same layout (chat · viewport · inspector · revision timeline) for everyone; depth depends on a *Basic / Advanced / Developer* switch, not on separate apps (progressive disclosure, §18).
2. **The viewport is the hero.** Everything else is quiet, warm, neutral. The model never disappears while the agent works: a new revision appears as a cross-fade over the previous one.
3. **Credibility over effect.** The six verification statuses (PASS/FAIL/WARNING/NOT_EVALUATED/INCONCLUSIVE/STALE) have six different icon shapes. The "Verified" label appears only when the gate said so. No analysis = "Concept", not "Verified". No wording like "safe" / "certified" (§14).
4. **The agent is visible, steerable and interruptible.** Live steps, a Stop button, a budget meter, and questions that need a decision as blocking cards — not as messages in the stream.
5. **Selection in 3D = context for the agent** (`@P-014`); locking a part = a hard boundary for the agent.
6. **Replay is the first public contact** (§21 mode 1) — we design it as a full screen, not an add-on.
7. **Desktop-first; ≤1023 px only Replay + chat read/write lite.** We do not pretend to be CAD on a phone.

---

## 1. Personas and goals

| Persona | Goal | What they must see within 60 s |
|---|---|---|
| **Maker** (beginner woodworker, does not know CAD) | Get a design that can be made with a hand saw, chisel and drill | 3D model, whether it is buildable, bill of materials |
| **Reviewer / AI Engineer** (showcase audience) | Judge the quality of the agent loop and the architecture | Replay with a real FAIL → repair → PASS; tool calls, code, cost |
| **Self-hoster / BYOK** | Run their own run at a controlled cost | Budget, model, the key is not stored |

The main UI acceptance scenario = the 12 steps from §26 of the plan. Each step has its place in this specification (table in §9).

---

## 2. Information architecture

### 2.1 Levels of detail (progressive disclosure)

| Level | For whom | What changes |
|---|---|---|
| **Basic** (default) | Maker | Verification as 1 sentence + 4 simplified rows; inspector without IDs/sources; no token bar; agent steps as readable sentences |
| **Advanced** | Advanced maker | + part IDs, generator parameters, requirement links, rule details, tolerances |
| **Developer** | Engineer | + status bar with tokens/cost/tools, Run Inspector, generator code, trace links |

The switch is in the user/settings menu + shortcut `Ctrl/⌘ + .`. The level is a user preference, not a project property.

### 2.2 Views (§18) → navigation

The plan lists 8 views. In the mockup the top bar has 4 modes and the left rail 6 items. Proposed split, so navigation is not duplicated:

**Viewport mode** (segment in the top bar — changes *what the center and the inspector show*):

| Mode | View from the plan | Appears from |
|---|---|---|
| Design | 1 Design | M1 |
| Exploded | 3 Exploded | M2/M3 (candidate for early addition: cheap, strong effect) |
| Assembly | 4 Assembly | M5 |
| Engineering | 5 Engineering (analyses) | M6 |
| Manufacturing | 6 Manufacturing | after M4 (BOM) / M6 |

**Left rail** (changes *the content of the left panel*, the viewport stays):

| Item | View from the plan | Content |
|---|---|---|
| Chat | 1 | chat + agent steps + questions |
| Project | 1 | requirements (REQ-xxx), design decisions |
| References | 2 | Reference Board |
| History | 7 | snapshots, branches, comparison (also enlarges the timeline at the bottom) |
| Runs | 8 | Run Inspector (visible from the Developer level) |

"Library" from the mockup (knowledge/materials) → post-MVP (RAG, §24); until then **we show no dead items**. Navigation contains only what works in a given milestone — unavailable modes are hidden, not greyed out (honesty + no frustration).

### 2.3 Screen map

```
Start (/)                    — new project, examples, Replay demo
 ├─ Workspace (/p/:id)       — Design / Exploded / Assembly / Engineering / Manufacturing
 │    ├─ Compare overlay     — two revisions, diff
 │    ├─ Run Inspector       — panel/full screen (Developer)
 │    └─ Export sheet        — formats + documents
 ├─ Replay (/replay/:id)     — the same Workspace in read-only mode + player
 └─ Settings                 — model, BYOK key, budget, detail level, language
```

---

## 3. Start screen

Goal: in one screen offer two paths — *design something* or *see how it works*. No onboarding wizard (anti-pattern: "complex onboarding").

```
┌──────────────────────────────────────────────────────────────────────────┐
│ ◭ Timber Studio                                    Replay demo   Settings │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│            Design furniture you can actually build.                      │
│     Describe it, add inspiration, and watch an AI design agent           │
│        model, check and refine it — step by step, fully auditable.       │
│                                                                          │
│   ┌────────────────────────────────────────────────────────────────┐     │
│   │ What do you want to make?                                      │     │
│   │ e.g. A three-tier plant stand, ~100 cm tall, light oak,        │     │
│   │ traditional joinery, no metal. I have a hand saw, chisels      │     │
│   │ and a drill. Beginner-friendly.                                │     │
│   │                                                                │     │
│   │ [+ Photo or link]   Height ▾  Material ▾  My tools ▾  Level ▾  │     │
│   │                                              [ Start designing → ]│   │
│   └────────────────────────────────────────────────────────────────┘     │
│                                                                          │
│   Watch a real run (no account, no key)                                  │
│   ┌────────────┐ ┌────────────┐ ┌────────────┐                           │
│   │ plant stand│ │ side table │ │ bookshelf  │   ← thumbnails + caption: │
│   │ ⚠→✓ 8 rev. │ │ 6 rev.     │ │ 11 rev.    │     "caught 1 collision"  │
│   └────────────┘ └────────────┘ └────────────┘                           │
│                                                                          │
│   Your projects  ▸ (list, if any exist)                                  │
└──────────────────────────────────────────────────────────────────────────┘
```

Behaviors:
- **Quick fields (Height / Material / My tools / Level)** are optional "helper chips": they insert text into the prompt **and** create initial requirements (REQ). The user writes free text; the chips only lower the entry barrier. No mandatory fields.
- "My tools" and "Level" feed *User memory* (§16) — with a short hint: "Used to choose joinery you can cut by hand."
- No key and live mode → after "Start designing" a Callout: "Live design needs your own API key (BYOK) or a local setup. [Add key] · [Watch a recorded run instead]". We do not hide the limitation.
- Replay thumbnails have a one-line description of what happened (e.g. "Caught a leg↔shelf collision, repaired it") — this is the main "hook" for the Reviewer.

States: *empty* (no projects — the "Your projects" section is hidden), *error* (examples cannot be loaded → static fallback with thumbnails from the bundle), *loading* (skeleton of 3 tiles at 4:3).

---

## 4. Workspace — layout

Starting point: the mockup `docs/plans/image.png` (consistent with §18). Layout approved; below are the dimensions, behaviors and **changes relative to the mockup**.

```
┌────────────────────────────────────────────────────────────────────────────────────┐
│ ◭ Timber Studio / Oak plant stand ▾  Rev.08 ▾ ●Saved │ Design Exploded Assembly …  │ ↶ ↷  Compare  Export ▾ ⚙ │ 56
├──┬───────────────────────────┬───────────────────────────────────┬─────────────────┤
│  │  AI Design Assistant      │                                   │ Part │ Project  │
│R │  ───────────────          │                                   │ ─────────────── │
│A │  [chat stream]            │        INTERACTIVE 3D             │ P-014 Shelf rail│
│I │  [Agent steps]            │          VIEWPORT                 │ Dimensions      │
│L │  [Question card]          │   (toolbar left, view cube        │ Material        │
│  │  ───────────────          │    bottom-right, gizmo)           │ Constraints     │
│64│  References (3) strip     │                                   │ Verification    │
│  │  Goals & constraints chips│                                   │                 │
│  │  [composer + @selection]  │                                   │                 │
├──┴───────────────────────────┴───────────────────────────────────┴─────────────────┤
│  Revision Timeline  [Key only] [Compare 05↔08] [Replay]   thumbnails →             │ 176
├────────────────────────────────────────────────────────────────────────────────────┤
│  ● Agent run: Design & validation (Rev.08) · 12 steps · 43.2 s │ tokens · $ │ tools │ trace │ 32
└────────────────────────────────────────────────────────────────────────────────────┘
```

### 4.1 Dimensions and responsiveness

| Zone | Width/height | Behavior |
|---|---|---|
| Top bar | 56 px | sticky |
| Rail | 64 px | icon + 11 px label; active: `--primary-tint` + 3 px bar on the left |
| Left panel | 360–440 px (default 400), resizable, collapsible to 0 (`[`) | one main task at a time |
| Viewport | the rest, min 480 px | always visible |
| Inspector | 320–380 px (default 340), collapsible (`]`) | |
| Revision timeline | 176 px, collapsible to a 40 px bar, height resizable | |
| Status bar | 32 px | only the Developer level has tokens/cost; Basic: agent state + "Stop" |

| Window width | Layout |
|---|---|
| **≥1440** | full, as above |
| **1024–1439** | inspector = drawer over the viewport (opens after a part is selected, `Esc` closes); left panel 360 |
| **768–1023** | full-screen viewport; chat and inspector as a bottom sheet with tabs; timeline as a thumbnail strip |
| **<768** | **Replay + chat (lite) + overview**; parameter editing, comparison and Developer unavailable. Message: "Editing works best on a larger screen." Body 16 px, targets ≥44 px |

### 4.2 Changes relative to the mockup (to be approved)

| # | Observation in the mockup | Recommendation |
|---|---|---|
| 1 | The left panel crams chat + steps + references + requirements + composer; in a longer conversation the chat has only a few rows | The chat gets the full available height; **References** and **Goals** collapse into one-line bars above the composer (3 thumbnails + "+2", chips with "+N more"); the full version on click = a rail item |
| 2 | The rail duplicates what is in the panel (Chat/References) | The rail *switches* the panel (§2.2) instead of keeping the same content in two places |
| 3 | Top bar: 8+ elements; an avatar is pointless in local/Replay mode | Avatar only when accounts exist; Undo/Redo moved to the viewport bar; "Saved" → *Saved · Rev.08*; settings in the menu |
| 4 | Verification shows only ✓ and "running" | Full 6 statuses + `STALE` with the cause (§6); `Structural analysis` without an analysis = `NOT_EVALUATED`, not omitted |
| 5 | The "Agentic ▾" titles are unexplained | Replace with **Autonomy**: *Ask before changes* / *Agentic (within budget)* — explicit HITL control |
| 6 | The mockup shows photorealistic plants/lighting | That is concept rendering. The real viewport = GLB with PBR materials, soft studio lighting, contact shadow. Plants are not modeled → "focus" in the spec (no promises to Makers) |
| 7 | No "agent is working on a new revision" state in the viewport | Add an overlay (§5.2) |
| 8 | The label "Validated · Ready" on Rev.08 | "Ready" suggests readiness to build; use **"Verified (checks run: 3 of 4)"** or "Concept" — per §15 |

---

## 5. Workspace elements

### 5.1 Left panel — chat and agent

Structure (from the top): header (`AI Design Assistant`, Autonomy) → stream → [StepList of the current run] → References bar → Goals bar → **composer**.

**Messages**
- User: a bubble on the right (`--primary-tint`), with `PartChip`/`ReferenceChip` markers as real objects (click = focus in the viewport / on the Board).
- Agent: no bubble, full width, 16 px. Short. Links to entities (`P-014`, `REQ-004`, `Rev.06`) are clickable mono chips.
- **Design decisions** as a separate card ("Decision: tapered legs, 25→40 mm — because REF-002 · satisfies REQ-004") — this is the visible layer of Decision history (§17). It contains *tool results and links*, not hidden chain-of-thought.

**StepList** (from the mockup — keep): `✓ Analyze references (3) 2.4 s`, `◌ Validate geometry…`, `○ Check woodworking`. Additions:
- a step expands → `ToolCallRow` (Developer: full I/O; Basic: one sentence),
- a step with an error: a `FAIL` icon + "Retrying (2/3)" — the **retry** is visible, not hidden,
- the whole thing collapses to one line when finished ("12 steps · 43 s ▸").

**Run control**
- `Stop` (always visible while working; `Esc` when the focus is in the chat) → the agent finishes the current tool, saves a checkpoint, message "Stopped after step 7. Nothing was lost — Rev.08 is saved." Resume: `Resume`.
- `BudgetMeter` in the panel header (Developer: tokens and $; Basic: "Plenty left / Almost at limit"). Past 80% — a Callout; at the limit — the agent stops and asks for a decision ("Raise limit / Stop here").

**QuestionCard** — the agent's question about a material ambiguity (§5, §18 "questions that need a decision"):

```
┌─ Agent needs a decision ──────────────────────────────┐
│ The tapered legs in REF-002 are 30 mm at the foot.     │
│ With your hand-saw requirement, a 25 mm foot is        │
│ hard to cut cleanly. Which should I use?               │
│  (•) 30 mm foot — easier to cut                        │
│  ( ) 25 mm foot — closer to the reference              │
│  ( ) Let me type something else…                       │
│                              [ Skip, decide for me ]  [ Continue ] │
└────────────────────────────────────────────────────────┘
```
Behaviors: the card is **pinned** above the composer until answered (it does not get lost in the stream), the agent is in the `Waiting for you` state (status bar + card title), sound/badge on the browser tab only if the user consented. "Skip, decide for me" stores the assumption as a decision marked "assumed". The options come from tools, not from free text.

**Composer**
- Auto-growing field (up to 6 rows), `Enter` sends, `Shift+Enter` new line.
- Above the field: **context chips** — selected parts (`@P-014 Shelf rail ×`), references, locked elements. This is exactly what goes to the agent (§18: selection → context). Removing a chip = removing it from the context.
- `+`: photo (drag&drop / paste / file), link (paste URL → immediately a "Fetching…" row → a reference card), "attach screenshot of viewport".
- While the agent works the composer is **not locked**: a new message = "queued" with an "Interrupt and send" option. The user does not lose their thought.

### 5.2 3D viewport (§18 — the most important element)

A floating **tool palette** (left edge of the viewport, as in the mockup): Select · Orbit/Pan/Zoom · Move-hint · Section/Isolate · Measure. Bottom right: **View cube**, *Shaded/X-ray* mode, *Fullscreen*. Bottom left: axis gizmo.

| Function (§18) | Interaction |
|---|---|
| Rotate / zoom / pan | LMB / wheel / MMB or `Shift+LMB`; pinch/two fingers on a trackpad; double-click on a part = *frame* |
| Perspective | Persp/Ortho toggle (`5`) + standard views (cube, `1`–`6`) |
| Selection | click = select (`--sel` outline), `Shift` = add, click on background = clear; a **name bar** at the bottom of the viewport: `P-014 · Shelf rail (middle) · Oak` |
| Hover | outline + tooltip with the name |
| Highlighting | from the inspector/timeline/rule → the viewport pulses once (reduced motion: solid outline) |
| Dimensions | *Dimensions* toggle (`D`): dimension lines for the selected part or the overall size; editing a value on the fly = a change in the inspector |
| Isolate / hide | `I` isolate selected, `H` hide, `Alt+H` show all; the number of hidden parts in the bar ("3 hidden — show") |
| Joint details | selecting a joint → a **floating mini-viewport** (like "Joinery detail" in the mockup) with the exploded joint + description; expandable to full screen |
| Materials | *Appearance* toggle: Material / Plain / Grain direction |
| Collisions | `--collision` overlay + a 3D marker labelled "Leg ↔ shelf rail · 1.8 mm interference"; click → this issue in the inspector |
| Simulation results | deflection/stress map overlay with a legend and the label "Simplified model — not a load rating" |
| Locking | `L` on the selected part → padlock + dashed outline; always visible (not only in the inspector) |

**Viewport accessibility (a Canvas is not accessible by itself)**
- Every part has a counterpart as an item in the **Parts** list (a tree in the inspector, *Project* tab): arrow-key navigation, `Enter` selects, `Space` isolates. Selection is synchronized both ways.
- Keyboard focus in the viewport area: arrows = orbit (Shift = pan, `+/-` = zoom), `Tab` = next part, `Esc` = clear.
- The name bar and `aria-live` announce: "Selected P-014 Shelf rail, oak, 480 by 28 by 18 millimetres."
- `prefers-reduced-motion`: no camera easing or auto-rotate.

**States**

| State | Behavior |
|---|---|
| Loading GLB | scene skeleton (floor + silhouette of the previous revision, if any), progress bar, no flicker |
| Agent is building a revision | the previous revision visible, a subtle banner at the top of the viewport: `◌ Building Rev.09…` (does not block rotating) |
| New revision ready | 300 ms cross-fade, changed parts get a `--diff-modified` outline for 1.5 s, toast "Rev.09 ready · 2 parts changed · [Compare]" |
| Generation error | the previous revision stays, a FAIL Callout in the viewport: "Couldn't build leg_02 (custom generator error). Agent is retrying." + a "View error" link (Developer: code and traceback) |
| No WebGL / weak GPU | message + static revision thumbnails + GLB export; **Replay still works** as an image sequence |
| Empty project | grey floor and the text "Your model will appear here as the agent works." |

### 5.3 Inspector (right panel)

Tabs: **Part** (if something is selected, otherwise redirects to Project) · **Project**.

**Part** — order, per the mockup: part header (name, mono ID, ⋮ menu: *Lock, Isolate, Ask agent about this, Copy ID*) → **Dimensions** (L/W/H, mm; inline editing) → **Material** (select + swatch) → **Constraints** (e.g. `[padlock icon] Linked to shelf width`) → **Joints** (list; click → mini-viewport) → **References** (thumbnails of linked REFs) → **Requirements** (REQ chips) → **Verification** (for this part) → **Warnings**.

Manual-edit rules (important — this is not manual CAD):
- The user **can** type a dimension. The change is not "magic": it is stored as a *user edit* in a new revision, affected verification results → `STALE`, the agent is informed; the field shows "Edited by you · Rev.09".
- The field has a padlock icon: locked by the user = the agent will not change it. Locked by a constraint = the text "Linked to shelf width (480 mm)" + an "Unlink" action with a warning about the consequences.
- A value outside a rule's range → an inline `WARNING` immediately (example: "Tenon is 4 mm from the edge — below the 6 mm rule R-JOINT-012"), not only after sending.

**Project** — *Requirements* (list of REQ-xxx: text, priority, source [user / reference / agent], status [met / violated / unchecked]) · *Design decisions* · *Parts tree* · *Materials*.
- Every requirement is editable and removable; changing a requirement → toast "Requirement changed · agent will re-check 3 results" and `STALE` status in the linked results.
- Requirements from the agent (inferred) are clearly marked "Inferred — confirm?" (separating facts from interpretation, §6).

### 5.4 Reference Board

A full panel when *References* is chosen in the rail; a shortcut bar in the chat.

```
┌ References (3) ───────────────────── [ + Image ] [ + Link ] ┐
│ ┌──────────┐ ┌──────────┐ ┌──────────┐                        │
│ │  photo   │ │  photo   │ │  photo   │   grid of 4:3 tiles    │
│ │ Oak grain│ │Tapered   │ │Mortise & │                        │
│ │ ✓ used   │ │ legs ✓   │ │ tenon ✓  │                        │
│ └──────────┘ └──────────┘ └──────────┘                        │
│ Drop images here, paste a screenshot, or paste a product link │
└────────────────────────────────────────────────────────────────┘
Reference detail (after a click):
┌ REF-002 · Tapered legs ───────────────── source ↗ ┐
│  [large thumbnail; (post-MVP) select a region]     │
│  Use for:  ☐Material ☐Color ☐Finish ☑Shape of: [legs ▾] ☐Joinery ☐Style │
│  Your note: “Like these, but slimmer”              │
│  ── What the agent extracted ──                    │
│  Facts from source   │  Agent's interpretation     │
│  Foot width: 30 mm*  │  Looks like ash, matte oil  │
│  *from product page  │  (confidence: medium)       │
│  Linked to: P-003, P-004 · REQ-004                 │
└────────────────────────────────────────────────────┘
```
- Two columns **Facts from source / Agent's interpretation** with a confidence label — the implementation of the rule of separating facts from interpretation (§6).
- "Use for" = checkboxes of traits (material, texture, color, finish, proportions, shape of an element, joint, style, function). Choosing an element → select a part (from the viewport: "Pick part…").
- Link: states `Fetching…` → `Ready` / `Couldn't read this page` (with a reason: blocked, too large, unsupported) + "Add a screenshot instead". Always show the source domain. Content from the page is marked *untrusted* (shield icon + tooltip "Fetched from the web; treated as untrusted data").
- Region-select (§24 post-MVP): the tile already has room for a *Region* tool, hidden until implemented.

### 5.5 Verification — the truth panel

This is the most important trust element. It appears in three scopes: **part** (inspector), **revision** (Project/Engineering), **chip on the timeline and in the header**.

```
Verification · Rev.08              Verdict: ✓ Passed the checks that were run   [Details ▾]
─────────────────────────────────────────────────────────────────────────────────────────
 ✓ Geometry              Valid — no issues                                        ›
 ✓ Assembly (simulation) Valid — 1 collision in Rev.07, resolved                  ›
 ✓ Craftsmanship rules   Thickness, joinery and clearances follow guidelines      ›
 ◌ Structural (simplified) Running… est. 8 s  ▓▓▓▓▓░░░░                          ›
 ○ Reference alignment    Not evaluated                              [ Run ]
```

**Revision verdict** (one of three labels; this is the gate's result, not the agent's opinion):

| Gate | UI label | Meaning for the Maker |
|---|---|---|
| All required criteria PASS | **Verified** (+ "X of Y checks run") | Passed the tests that were run |
| FAIL / WARNING requiring repair | **Needs repair** (the agent is working or waiting) | |
| Missing required analyses / INCONCLUSIVE | **Concept** | Saved, but not a "construction design" (§15) |

Rules:
- "Verified" always comes with a click-through note: "What this means" → "All required checks ran and passed. This is a simplified analysis, not a certified load rating or safety guarantee." (§14, §27)
- `INCONCLUSIVE` has a separate description per tool. For assembly: "No assembly path found within the supported motion model. This does **not** prove it can't be assembled." (§13)
- `STALE`: the row is greyed out, the result struck through, with the reason: "Out of date — P-014 changed in Rev.09." Actions: `Re-run` / "Agent will re-run automatically" (depending on Autonomy).
- Clicking a row → **Problem detail**: description, evidence (numeric values), highlighting in the viewport, the related rule (ID, source, severity: *hard / recommendation / heuristic*, version), actions: `Ask agent to fix`, `Ignore this warning` (WARNING only; stores a decision), `Open source` (post-MVP: a knowledge excerpt).
- We visually distinguish **hard constraints** (FAIL = red octagon) from **recommendations/heuristics** (WARNING = amber triangle) — we never present an LLM heuristic as a formal rule (§11).
- Status update: `aria-live="polite"`; FAIL: `role="alert"`.

### 5.6 Revision timeline and comparison

Revision card (from the mockup — keep): **thumbnail (rendered at snapshot time), number, 1-line description, status**. The card background color = the status tint + an icon (✕ in Rev.05, ✓ in Rev.08); the **current** one = a `--primary` frame + "(current)".

| Interaction | Behavior |
|---|---|
| Click a card | immediately shows the revision's geometry (no LLM, §17), the viewport gets a banner **"Viewing Rev.05 (read-only) — Restore / Compare / Back to current"** |
| Hover | enlarged thumbnail + list of changes (parts added/changed) |
| `Key only` | filter: revisions with significant events (first concept, FAIL, repair, approval) |
| **Restore** | creates a **new** revision with the content of the old one (`Rev.09 — restored from Rev.05`); history is never overwritten (auditability). Toast with `Undo` |
| **Fork** | "Try an alternative from here" → a new branch: the timeline shows a lane under the main one, the branch name is editable; (post-MVP — §24) |
| **Compare** | comparison mode: pick two revisions; *overlay* (diff in one viewport) or *side-by-side* (synchronized cameras) |
| Agent events | under the card, mini-markers with a tool icon (SVG); on click: the agent steps that produced this revision → opens StepList or Run Inspector |

**Compare**: diff legend — `Added` (solid green), `Removed` (dashed red), `Modified` (dotted amber) + a change list on the right ("P-014 Shelf rail — length 480→520 mm", "+ joint J-009"). Changes in verification statuses: "Assembly: FAIL → PASS".

### 5.7 Status bar

`● Agent run: Design & validation (Rev.08) · 12 steps · 43.2 s │ 142,310 tokens ($0.286) │ Tools: CAD · Assembly Sim · Rules │ View trace ↗`
- Basic: only the agent state + `Stop`. Developer: everything; "View trace" opens the Run Inspector (local) or Langfuse (new tab, with the ↗ icon and an external label).
- States: `Idle` · `Working…` · `Waiting for you` · `Stopped` · `Error — retrying (2/3)` · `Budget reached`.
- Cost is *estimated*; tooltip: "Estimated from token counts; may differ from your provider's bill."

---

## 6. Critical flows

### Flow A — First concept (§3, §26 steps 1–3)
1. Start → description + photos/link → **Start designing**.
2. The Workspace opens immediately (we do not wait for the model). The chat shows the parsed requirements as chips (`Oak (solid)`, `3 tiers`, `≈700–900 mm`, `Traditional joinery`). **The user can correct them before the agent goes beyond the concept** — with Autonomy = *Ask before changes* a QuestionCard appears: "Does this look right?".
3. StepList: *Analyze references → Propose concept → Generate CAD*. Viewport: the first "massing" (Rev.01, as in the mockup) → fast, even if rough; then proportions (Rev.03).
4. End of the concept: a toast + a revision chip. The agent proposes the next step in one sentence + a button (`Continue with details`).

### Flow B — Validation → problem → repair (§26 steps 5–10 — **key for the showcase**)
1. The gate returns `FAIL` → the revision on the timeline gets a tint and a ✕ icon; **the viewport highlights the collision**; the row in Verification blinks once.
2. The agent starts the repair without asking (Autonomy=Agentic) — StepList: "Diagnosing: leg ↔ shelf rail overlap 1.8 mm → adjusting tenon length" (steps visible; the decision as a card).
3. Rev.06 (repair) → re-validation → ✓. Revision card: "Collision resolved + joinery detail".
4. In Verification the row "Assembly: Valid — previously 1 collision (Rev.07), resolved" — **the problem's history is kept, not erased**.
5. The user can at any time use `Compare 05 ↔ 06` to see exactly what changed.

Rule: **we do not hide failures**. A FAIL stays in the history, is visible on the timeline and in Replay. This is the product's advantage (§26: "the loop actually working, not a staged narrative").

### Flow C — Change through selection (§3 end)
1. Click on a leg in the viewport → the inspector shows the part, the composer gets a chip `@P-003 Leg`.
2. The user writes: "Make these legs more like the second photo. Don't change shelf height or position."
3. The system turns the second part into a **lock**: a suggestion under the composer — "Lock shelf positions (P-010–P-012)? [Lock] [No]". Locked objects have a padlock in the viewport.
4. The agent executes: previous requirements preserved (Project → Requirements unchanged, only `REQ-004` updated) — toast "3 requirements preserved · 1 updated".
5. Re-validation of affected results; the rest stay PASS (not `STALE`), because dependencies are known.

### Flow D — Replay (§21 mode 1)
The same Workspace; differences:
- A permanent banner (yellow-neutral, not alarming): `Replay of a recorded run — no AI is running. [Fork this to try it yourself]`.
- A **player** replaces the composer: ⏮ ◀ ▶/⏸ ▶▶ + an event slider (markers: ✕ FAIL, ✓ PASS, key icon = tool call; all as SVG icons, not emoji), speed 1×/2×/4×, "Skip to next event".
- The chat replays messages and steps; the viewport changes revisions; Verification reflects the state **at that moment** (not at the end).
- Everything clickable as live (selecting, rotating, tool calls, code, trace, comparison) — Replay is read-only for the *project*, not for *viewing*.
- "Fork" → if there is no key: a Callout "Continue with your own key (BYOK) or run locally" + a link to the README. We do not force sign-up.
- Static hosting: everything from saved artifacts; no UI assumes a backend in this mode.

### Flow E — Changing a requirement mid-way (§26 step 12)
Editing REQ-xxx (or a new message) → result: linked results become `STALE` → the agent says "This affects 3 checks. Re-validating." → a new revision. The history shows *why* the revision was created (link to the requirement).

### Flow F — Errors and interruptions
| Situation | Behavior |
|---|---|
| A tool failed | StepList: `FAIL` + "Retrying (n/3)"; when exhausted: a card "I couldn't build this part. Options: [Try a simpler joint] [Let me describe it differently] [Stop]" |
| SSE connection lost | status bar: `Reconnecting…`; events after recovery are pulled in (checkpoint resume), no duplicates; after 30 s: "Connection lost. Your project is saved. [Retry]" |
| Budget limit | agent stopped, a Callout with a decision (raise the limit / finish) |
| Invalid BYOK key | an error row at the key field, not a generic toast; the agent does not start |
| Blocked link (SSRF, size, type) | a reference tile with the reason and an alternative (screenshot) |
| Sandbox inactive publicly (§10) | for custom Python: "Custom code runs only in local/self-hosted mode. In the public demo, you can replay recorded runs." |

### Flow G — BYOK / settings
Panel: *Provider* (Anthropic / OpenAI / Gemini / OpenAI-compatible) → *Model* (with a capability description: vision ✓/✗, tool calling ✓/✗) → *API key* (password field, "Stored only in this browser session — never saved on our servers." — **only if this is true in the implementation**) → *Budget per run* (slider + estimate: "Typical design: $0.30–0.80") → *Autonomy* → *Detail level*. Connection test via a button. For local models (Ollama/LM Studio): a warning about tool-calling/multimodality limitations.

### Flow H — Export and production
The **Export ▾** button (always available; unavailable formats hidden):

| Group | Items | Available from |
|---|---|---|
| 3D | GLB (preview), STEP (CAD), BREP | M1 / M3 |
| Documents | Bill of materials (CSV/PDF), Cutting plan, Part drawings (SVG/DXF), Assembly instructions (PDF) | after M4–M6 |

**Manufacturing** mode: a BOM table (part · material · dimensions · quantity) with an alternative for screen readers, a cutting plan (boards and layout), the user's tools vs required ("You have: hand saw, chisels, drill — all needed tools ✓"). An export from an unverified revision (Concept) gets a watermark/header "Concept — not fully verified".

---

## 7. Run Inspector (Developer level, §19)

A full panel instead of the left panel, or an overlay on the viewport (toggle).

```
┌ Run #42 · Design & validation · Rev.05→08 ─────────────── Langfuse ↗ ┐
│ Filter: [All] [Model] [Tools] [Errors]      Cost $0.286 · 142k tok   │
├───────────────┬──────────────────────────────────────────────────────┤
│ ▾ 1 analyze_references   2.4 s │  Tool call · rebuild_geometry        │
│   ▸ inspect_reference  0.9 s   │  Input (JSON)     Output (JSON)      │
│ ▾ 2 propose_concept      4.1 s │  { "part_id": "P-003", … }           │
│ ▾ 3 generate_cad         6.8 s │  ── Generated code (diff vs prev) ── │
│   ▸ execute_custom_generator   │   def build(height_mm=750, …):       │
│ ✕ 4 check_collisions     3.2 s │  ── Linked revision: Rev.05 ──       │
│ ▾ 5 diagnose …                 │  ── Tokens in/out/cached · latency ──│
└───────────────┴──────────────────────────────────────────────────────┘
```
- Left column: the event tree (the full version of `StepList`), status icons from MASTER; right: details of the selected event (I/O in mono, folding of large JSONs, copy).
- Generator code with syntax highlighting and a diff against the previous version; on error — a traceback.
- Every event has a link to the related revision (timeline ↔ trace both ways; §19).
- **Redaction**: API keys and sensitive data never appear in the UI/trace (requirement of §19). A "redacted" field with a padlock icon if the backend masks it.
- Mono 13 px; copying an ID with one click.

---

## 8. Microcopy and tone

Rules: concrete, calm, no AI enthusiasm ("Great question!"), no promises. The agent says what it **did and checked**, not what it "feels".

| Context | Text |
|---|---|
| Empty chat | "Describe what you want to build. Add photos or links for inspiration." |
| Run start | "I'll start with the overall proportions, then add joinery and check it." |
| FAIL | "Check failed: leg and shelf rail overlap by 1.8 mm. I'll adjust the tenon length." |
| Repair | "Fixed. Re-ran geometry and assembly checks — both pass." |
| Verified | "Passed the checks that were run." (+ "What this means") |
| Concept | "Concept — some required checks haven't run yet." |
| INCONCLUSIVE assembly | "No assembly path found with the supported motion. This doesn't prove it can't be assembled." |
| STALE | "Out of date — P-014 changed after this ran." |
| Structural | "Simplified analysis. Not a certified load rating." |
| Stop | "Stopped. Rev.08 is saved — you can continue anytime." |
| Key error | "That key didn't work with <provider>. Check it and try again." |

Never: "Safe", "Guaranteed", "Ready to build" (without an explicit verification status), "Perfect".

---

## 9. Mapping the showcase scenario (§26) to the UI

| Scenario step | Where in the UI |
|---|---|
| 1 References + description | Start / composer + Reference Board |
| 2 The agent identifies reference traits | StepList "Analyze references", Facts vs Interpretation |
| 3 Initial 3D concept | Viewport Rev.01–03, timeline |
| 4 Detailed geometry + joints | Rev.04+, joint mini-viewport |
| 5–6 Independent validation finds a problem | Verification `FAIL`, collision in the viewport, Rev.05 red on the timeline |
| 7–8 Diagnosis and repair / custom code | StepList + decision card; Run Inspector (code, diff) |
| 9–10 Re-validation and confirmation | `FAIL → PASS`, the problem's history kept |
| 11 Review of revisions, code, decisions | Timeline, Compare, Run Inspector, Project → Decisions |
| 12 Requirement change | Flow E |

---

## 10. Accessibility (checklist aligned with the skill's rules)

- [ ] Text contrast ≥4.5:1, components ≥3:1 — values in MASTER §1 are measured
- [ ] No information conveyed by color alone (6 statuses = 6 shapes; diff = pattern)
- [ ] All viewport functions available from the keyboard; the Parts list as an alternative to clicking in the Canvas
- [ ] Tab order: top bar → rail → left panel → viewport → inspector → timeline → status bar
- [ ] `aria-live` for agent progress (polite) and errors/FAIL (assertive/`role="alert"`)
- [ ] `prefers-reduced-motion`: no camera animation, auto-rotate, assembly animation (stepping instead of smooth), pulsing
- [ ] Alt/aria-label for reference and revision thumbnails ("Rev.05, validation failed, assembly collision"); icon buttons with `aria-label`
- [ ] Inputs with `<label>`; errors close to the field
- [ ] Keyboard shortcuts can be disabled; a list under `?`
- [ ] The BOM table as a real `<table>`; simulation charts/overlays with a tabular equivalent
- [ ] No horizontal scroll at ≥768; reflow at 768 / 1024 / 1440

Shortcuts (initial set): `V` select · `F` frame · `I` isolate · `H` hide · `L` lock · `D` dimensions · `5` persp/ortho · `1–6` views · `[` `]` panels · `⌘/Ctrl+K` command palette · `⌘/Ctrl+Z` undo · `Esc` clear/close/stop · `?` help.

---

## 11. UI scope by milestone (minimum for an attractive demo, §28 item 11)

| Milestone | UI to deliver | UI acceptance criterion |
|---|---|---|
| **M1 Vertical slice** | Start (text field only), Workspace layout (chat + viewport), StepList from streaming, GLB loading, orbit/zoom, design tokens | Prompt → a model in the viewport after a dozen or so seconds; steps visible live; no layout jumps |
| **M2 Stateful multimodal** | Photo upload/link, Reference Board (grid + "Use for"), requirement chips, part selection + chip in the composer, Part inspector (read-only) | Clicking a part → the agent receives `@P-xxx`; requirements survive the next message |
| **M3 Harness & verification** | Verification panel (6 statuses), QuestionCard, Stop/BudgetMeter, collisions in the viewport, part lock, error/retry button | FAIL visible in the viewport and the panel; Stop halts the run; STALE after an edit |
| **M4 Auditable showcase** | Revision timeline, Restore, Compare (overlay), Replay with a player, Run Inspector, cost/tokens, Exploded | The full §26 scenario replayable in Replay without a backend |
| **M5+** | Assembly (animation + stepping), Engineering, Manufacturing, region-select, fork/branches | per the plan |

Conclusion: M1–M3 are enough for a "complete loop", but **Replay and the timeline (M4)** are what impress a public audience — consider building a minimal revision timeline (thumbnail + status) already in M3, because FAIL→repair is the heart of the showcase.

---

## 12. Technical dependencies affecting UX (to be settled during planning)

1. **A stable GLB ↔ `part_id` mapping** (plan §28). Selection, hover, diff and collisions require the GLB node name = the part ID. Without it the whole interaction model collapses — worth a proof of concept before M2.
2. **Revision thumbnails** must be rendered server-side at snapshot time (consistent, deterministic), not captured from the client viewport.
3. **SSE events** should carry `revision_id`, `run_id`, `step_id`, so the timeline, StepList and Run Inspector can link to each other (§17).
4. **A validation result must have a `revision_id` and a list of dependencies** (parts/requirements), otherwise `STALE` cannot be shown honestly nor selectively invalidated.
5. **Replay as a static bundle**: events + GLB per revision + thumbnails + results. The UI must work from this data alone.
6. **The public sandbox is disabled** → the UI has a capability flag (`custom_code`, `live_agent`, `byok`) and hides/communicates features based on it.

---

## 13. Open questions

Decisions already made after review of the v2 mockups are recorded in `docs/design/v2-ui-reference.md` (separate chat per tab, Trace available to everyone but hidden from the first view, Analysis as a normal tab, Restore creates a new revision). The remaining questions:

1. **Do you accept splitting "viewport modes" (top bar) vs "panels" (rail)** instead of 8 equal views? (§2.2) — superseded in v2 by tabs Design | Assembly | Analysis and the "⋯" menu.
2. **Basic/Advanced/Developer** as a global switch — or would you prefer only Basic + Developer?
3. **UI language**: English in the MVP (as in the mockup) or PL/EN from the start?
4. **Dark mode** — the plan does not require it; the tokens are prepared (semantic names), but I did not design it. Postpone until after M4?
5. **Should "Restore" create a new revision** (my recommendation, preserves the audit) or move the HEAD pointer back?
