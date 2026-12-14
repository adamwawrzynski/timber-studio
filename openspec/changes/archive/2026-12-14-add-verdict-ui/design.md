## Context

The backend contract (see `add-verification-gate` and `docs/design/event-contract.md`, "Slice 2 additions") already carries everything the UI needs, with no new event type:
the report is the `output` of a `step.finished` for a step named `verify_design` (`kind="check"` from the completion gate, `kind="tool"` when the agent calls the tool), and the
endpoint `GET /projects/{id}/verification` returns `{ revision_number, report, stale }` with staleness computed on read. The web already folds steps into `StepView`s
(`output: Record<string, unknown> | null`), renders them as `StepLine`s and opens `StepDrawer`; statuses are shown with `StatusBadge` (icon + label + tone class) and the
`--status-*` tokens already exist for all six statuses (`design-system/MASTER.md` "Six statuses"). Only the `.status--inconclusive` and `.status--stale` classes are missing.

## Decisions

1. **Where the verdict comes from.**
   - *Step lines and the drawer* read the report from the step's own `output`: no extra request, works on reload (the app already rebuilds steps from stored events), and is the
     **historical** result of that check. A line is never marked stale: "Needs repair, then Pass" in one run stays readable as the story it was.
   - *The top-bar chip* answers "is the design as it is now verified?", so it uses the endpoint, which applies `mark_stale` server-side (one source of truth, the web does not
     compare revision numbers itself).
2. **Detection, not a registry.** `parseVerificationReport(output)` is a pure type guard: `verdict ∈ {PASS, REPAIR, INCONCLUSIVE}`, `checks` is an array whose items have a
   string `check_id`, a known `status`, a boolean `required` and a string `message`, plus `revision_number` (number) and `summary` (string). Any miss returns `null`. A step is
   treated as a verification step when `name === "verify_design"`, `status === "ok"` and the parse succeeds; the `kind` is not consulted (gate and tool produce the same step).
3. **Pill look** (shape + label + colour, per `MASTER.md`; label strings in `en.ts` under `verdict.*`):

   | Verdict | Icon shape (lucide, SVG) | Tone class | Label |
   |---|---|---|---|
   | `PASS` | circle + check (`CircleCheck`, as for `ok`) | `status--pass` | Pass |
   | `REPAIR` | octagon + cross (`OctagonX`, the FAIL shape) | `status--fail` | Needs repair |
   | `INCONCLUSIVE` | question mark in a circle (`CircleQuestionMark`, also exported as `CircleHelp` in the installed lucide-react 1.91) | `status--inconclusive` (new) | Inconclusive |
   | stale (top bar only) | clock (`Clock`/`History`) + struck-through `Rev.NN` | `status--stale` (new) | Stale |
   | none (top bar, a revision exists, no report) | dashed circle (`CircleDashed`) | `status--not-evaluated` | Not verified |

   `REPAIR` uses the FAIL shape because the semantics are "a required check failed" (blocks "Verified"); the label says what to do. Per-check statuses in the drawer reuse the same
   shape per status (`PASS`, `FAIL`, `WARNING`, `NOT_EVALUATED`, `INCONCLUSIVE`, `STALE`), including `WARNING` (`TriangleAlert`, already used) and `NOT_EVALUATED` (`CircleDashed`).
   Contrast comes from the existing token pairs (all ≥ 5:1); the stale variant keeps colour *and* a different shape *and* the word "Stale".
4. **Drawer.** For a valid report the "Details" tab keeps Status and Duration, then shows `Revision Rev.NN`, the verdict pill, `summary`, and an ordered list of checks. Each check:
   name (`check_id`, monospace), status pill, `required` marker (text "required"), `message`, and its `part_ids` as plain text. The existing Input/Output JSON stays below, so nothing
   the user could see before is lost. Raw tab unchanged.
5. **Chip refresh.** `useVerification(api: VerificationApi, projectId, revisionNumber, runsFinished)` (`VerificationApi` is a separate `Pick` of the client, so the existing `ProjectApi` fakes stay valid) fetches on mount and whenever `revisionNumber` or the number of finished runs changes;
   `runsFinished` is derived in `App` from the run statuses `useProject` already tracks (`statuses` entries that are not `running`). Rapid changes drop stale responses (request counter).
   A failed fetch keeps the previous value and shows nothing alarming (the chip is secondary; the error state of the whole app is unchanged). No polling, no SSE.
   `shortcut:` a check step that finishes mid-run is shown on its step line immediately but the chip updates at run end; add a refresh on `step.finished` of `verify_design` if that lag matters.
6. **Placement.** Pill on the step line, right of the summary and left of the existing status badge; chip in the top bar right after the revision label (`Rev.06`), inside a
   `role="status"` element so a verdict change is announced politely. The full `Rev.06 ✓ 3 of 4 checks` popover is deliberately not built (follow-up).
7. **No new text in the transcript.** The assistant's message is untouched; the verdict is UI state, not model output (§15: the harness decides).

## States to cover (the UI never invents a verdict)

| Situation | Step line | Top-bar chip |
|---|---|---|
| gate running | line shows the running spinner and "running" (existing), no pill | unchanged until the run ends |
| `REPAIR` then `PASS` in one run | two lines: `Needs repair`, then `Pass` (each its own summary) | `Pass` after the run ends (report for the final revision, not stale) |
| `INCONCLUSIVE` | pill `Inconclusive`, summary says why (e.g. kernel unavailable) | `Inconclusive` |
| newer revision after the report | lines unchanged (history) | `Stale` + struck-through `Rev.NN` of the report |
| step finished with `error` (gate crash) | existing error display, no pill | unchanged |
| output not a report | existing summary text, no pill | – |
| revision exists, no report (`TIMBER_VERIFY=off`, old projects) | – | `Not verified` |
| no revision yet | – | no chip |

## Contract addition (also written to `docs/design/event-contract.md`)

`output` of a `verify_design` step: `{ revision_id: string, revision_number: number, verdict: "PASS"|"REPAIR"|"INCONCLUSIVE", stale: boolean, summary: string, checks: { check_id: string,
status: "PASS"|"FAIL"|"WARNING"|"NOT_EVALUATED"|"INCONCLUSIVE"|"STALE", required: boolean, message: string, part_ids: string[], details: object }[] }`. The web reads only the listed fields and
ignores `details`. `GET /projects/{id}/verification` → `{ revision_number: number | null, report: <the same shape> | null, stale: boolean }`; when stale the report has verdict `INCONCLUSIVE`,
every check `STALE` and `stale: true` (the original verdict is not kept, which is why the chip shows the report's `revision_number` struck through rather than the old verdict).

## Testing approach

Vitest + Testing Library with fixtures (`api/fixtures.ts` gets a `verificationReport()` builder and a `verify_design` step builder); the app-level tests use the existing fake `ProjectApi`, extended with
`getVerification`. No backend is needed. jsdom already renders `lucide-react` SVGs (used by `StatusBadge`). One visual risk stays: contrast and layout of the chip are checked by token value, not in a browser,
until the G.5/G.6 browser check can run.

## Risks

- The reference shows the verification entry as a button with a popover; we ship a read-only chip first. If the user wants the popover, it replaces the chip, it does not conflict with it.
- `lucide-react` icon names can change between versions (`CircleQuestionMark`, `CircleDashed` and `Clock` exist in the installed 1.91); keep one icon per shape.
- The run card has no "design verified" line of its own (the pill on the step line is it); if a transcript-level summary is wanted later it is a separate requirement.
