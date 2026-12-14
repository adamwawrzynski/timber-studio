# Timber Studio — Design System (MASTER)

Source of truth for tokens and visual rules. Screens, flows and states: `docs/design/v2-ui-reference.md` (current layout) and `docs/design/ux-spec.md`.
Per-screen overrides: `design-system/pages/<screen>.md` (if it exists, it wins over this file).

Direction: **"a woodworking shop in a gallery"** — warm paper, deep green, wood only where it is content (thumbnails, references, viewport). The interface should be quiet so the 3D model is the only hero. A blend of: CAD tool (density, precision) + Cursor (agent panel) + modern AI app (streaming, action cards).

Why not the skill generator's output: it returned a landing-page pattern (gold CTA, "single column"), which does not fit a workspace. Kept from it: Inter, the accessibility/interaction rules and the anti-patterns.

## 1. Colors

All text/background pairs below are measured (WCAG 2.x). Color is never the only carrier of meaning (see §4).

### Neutrals (warm)

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `--canvas` | `#F6F2EA` | app background | — |
| `--surface` | `#FFFFFF` | panels, cards, inputs | — |
| `--surface-sunken` | `#ECE7DC` | row backgrounds, tabs, read-only fields | — |
| `--ink` | `#1F1B16` | primary text | 15.3:1 on canvas |
| `--ink-muted` | `#5C5347` | secondary text, labels | 6.8:1 on canvas, 7.5:1 on surface |
| `--placeholder` | `#7A7064` | placeholder | 4.9:1 on surface |
| `--line` | `#E4DDD0` | decorative separators (not control borders) | 1.5:1 — decoration only |
| `--line-control` | `#8A8072` | borders of inputs, checkboxes, secondary buttons | 3.9:1 on surface, 3.5:1 on canvas (≥3:1 for UI components) |

### Brand / action

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `--primary` | `#1F5C3F` | CTA, active mode, selection, focus ring | white text 7.9:1; 7.1:1 on canvas |
| `--primary-hover` | `#17492F` | hover/pressed | — |
| `--primary-tint` | `#E3F3EA` | background of the selected card, current revision | — |
| `--oak` | `#B98A4E` | **decoration only** (logo icon, texture accents, material indicator) | 2.8:1 — never text |

One action color (green). Oak is an ornament, not a signal. No gold or gradients on buttons.

### Verification statuses (1:1 with the gate statuses from §15 of the plan)

Six statuses, each with its **own icon shape** + a text label + a color. Text on the tint meets ≥5:1.

| Status | Icon (shape) | Text | Background (tint) | Contrast | Meaning for the user |
|---|---|---|---|---|---|
| `PASS` | circle + ✓ | `#1B6B41` | `#E3F3EA` | 5.7:1 | Checked and compliant |
| `FAIL` | octagon + ✕ | `#A8231B` | `#FBE5E3` | 6.0:1 | Checked and non-compliant — blocks "Verified" |
| `WARNING` | triangle + ! | `#7A4E00` | `#FFF1D6` | 6.4:1 | Meets hard rules, but a recommendation/heuristic is violated |
| `NOT_EVALUATED` | dashed circle (○) | `#5C5347` | `#ECE7DC` | 6.1:1 | The analysis was not run |
| `INCONCLUSIVE` | diamond + ? | `#53479A` | `#ECE9F7` | 6.4:1 | The tool could not decide (e.g. no path found ≠ impossible assembly) |
| `STALE` | clock/cycle arrow ⟳ + struck-through result | `#35617F` | `#E4EEF5` | 5.6:1 | The result referred to an older revision; needs recomputing |

### 3D viewport

| Token | Hex / style | Use |
|---|---|---|
| `--vp-bg` | gradient `#EFEBE3` → `#E4DED1`, floor: grid `#D9D2C3` | scene background |
| `--sel` | `#1F5C3F` outline 2px + 12% translucent fill | selected part |
| `--hover` | `#1F5C3F` outline 1px, 60% | hovered part |
| `--lock` | padlock icon + dashed `#5C5347` outline | part locked against the agent |
| `--collision` | `#A8231B` 35% fill + outline + 3D marker | collision from the validator |
| `--diff-added` / `-removed` / `-modified` | green / red / amber **+ different outline pattern** (solid / dashed / dotted) | revision comparison |
| Axes | X `#C0392B`, Y `#2E8B57`, Z `#2F6DB5` | gizmo (CAD convention, kept) |

## 2. Typography

| Role | Font | Notes |
|---|---|---|
| UI, headings, chat | **Inter** 400/500/600 | `font-feature-settings: "tnum" 1, "cv11" 1` for dimensions |
| IDs, code, trace, JSON, tools | **JetBrains Mono** 400/500 | `P-014`, `REQ-004`, `rebuild_geometry` always mono |

Scale (px, desktop): 12 (meta, chip) · 13 (dense lists, inspector) · **14 (UI body)** · 16 (chat, agent messages) · 20 (panel title) · 28 (start screen title).
Line height 1.5 (body), 1.3 (headings). Max text width in chat ≈ 68 characters. <768 px: body 16 px.
Numeric values (mm, kg, tokens, cost) are always `tabular-nums`, with the unit in a separate, muted span.

## 3. Spacing, shape, depth

- 4 px grid; steps: 4 · 8 · 12 · 16 · 24 · 32.
- Radii: 6 (inputs, chips) · 10 (cards, buttons) · 14 (floating panels). No full "pills" except chips.
- Depth through **border + subtle shadow**, not blur/glass: card = `1px --line` + `0 1px 2px rgb(31 27 22 / 6%)`; floating (menus, popovers, mini-viewport) = `0 8px 24px rgb(31 27 22 / 14%)`.
- z-index scale: 0 content · 10 sticky panel headers · 20 floating viewport tools · 30 popover/menu · 40 drawer · 50 modal · 60 toast.

## 4. Rules (mandatory)

**Accessibility (CRITICAL)**
- Text contrast ≥4.5:1, UI components ≥3:1 (hence `--line-control`, not `--line`).
- Focus ring: 2 px `--primary` + 2 px white gap, on every interactive element, including in the viewport (a selected part gets a ring + its name in the bar).
- Color ≠ the only signal: status = icon + label + color; diff = outline pattern + color.
- Icon buttons: `aria-label` + tooltip (400 ms delay). Icons: Lucide, 20 px, stroke 1.75. **No emoji as icons.**
- Validation results and agent errors: `role="alert"` (FAIL) / `aria-live="polite"` (progress). Never just a red border.
- `prefers-reduced-motion`: disable camera easing, auto-rotate, assembly animation (replace with stepping) and pulsing.

**Interaction (CRITICAL)**
- Touch/click target ≥44×44 px below 1024 px; on desktop ≥32 px (dense lists) with a 44 px hit area where possible.
- Every clickable element: `cursor-pointer`, visible hover (color/border change, **not** `scale`).
- A button during an async operation: disabled + spinner + a verb label ("Exporting…").
- Destructive actions (delete part, restore revision) — offer `Undo` in an 8 s toast instead of a confirmation modal when reversible; a modal only for irreversible ones.

**Motion**: 150–250 ms, ease-out, only `transform`/`opacity`. A new revision appearing in the viewport: 300 ms cross-fade (the previous one stays visible until the new one is built — no flicker or empty scene).
**No layout jumps**: reserve space for streamed text, thumbnails (fixed 4:3 ratio) and analysis results (a skeleton of the final height).
**Consistency**: one icon set, one action color, one column width within a panel.

## 5. Base components (names for implementation)

`Button` (primary / secondary / ghost / danger) · `IconButton` · `SegmentedControl` (modes) · `StatusBadge` (6 statuses) · `StatusRow` (badge + title + description + chevron) · `Chip` (requirement, reference trait; removable) · `PartChip` (`@P-014 Shelf rail`) · `RevisionCard` (thumbnail + number + description + status) · `StepList` (agent steps) · `ToolCallRow` (mono, expandable I/O) · `QuestionCard` (agent question with options) · `BudgetMeter` · `DimensionField` (label + value + unit + padlock) · `ReferenceTile` · `Callout` (info/warn/error with icon) · `EmptyState` · `Skeleton` · `Toast` · `Kbd`.

Implementation (a proposal, to be confirmed during planning — the plan forbids adding dependencies "just in case"): Tailwind + Radix/shadcn primitives (focus, dialog, tabs, tooltip, a11y for free), Lucide, `react-resizable-panels` for panels, React Three Fiber for the viewport.
