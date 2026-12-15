## ADDED Requirements

### Requirement: WEB-FRONTEND-150 — History opens in place of the chat
A History panel SHALL replace the chat (the chat stays mounted so runs keep streaming) with a "← Back to chat" control that closes it and returns focus to the control that opened it. The viewport SHALL stay live while it is open. The panel SHALL open from the popover's "Open full history" link.

#### Scenario: WEB-FRONTEND-150.S1 — Open and go back
- **WHEN** "Open full history" is activated in the revision popover and then "← Back to chat"
- **THEN** the History panel is shown instead of the chat with the viewport still rendered, and afterwards the chat is shown again

### Requirement: WEB-FRONTEND-151 — The revision list shows status, summary and run link
The panel SHALL list every revision newest first with its number, summary, the verdict pill of its verification report ("Not verified" when it has none; verdict loaded per revision, a failed load marks that row only) and, when `run_id` is set, a link that opens that run's trace when a trace handler is supplied. A revision with a failing verdict SHALL stay listed.

#### Scenario: WEB-FRONTEND-151.S1 — Rows carry verdict and summary
- **WHEN** the project has three revisions, Rev.02 with verdict `REPAIR`
- **THEN** three rows are listed newest first, Rev.02 shows the "Needs repair" pill and every row shows its summary

### Requirement: WEB-FRONTEND-152 — Pick A and B
Each row SHALL offer "Set as A" and "Set as B" (`aria-pressed`). By default A is the previous revision and B the current one. When A and B are set the panel SHALL load `GET /revisions/{a}/diff/{b}`; A equal to B SHALL show "Nothing to compare" without a request.

#### Scenario: WEB-FRONTEND-152.S1 — Choosing A and B loads the diff
- **WHEN** Rev.01 is set as A and Rev.03 as B
- **THEN** `getRevisionDiff(projectId, 1, 3)` is called once and the what-changed card is shown

#### Scenario: WEB-FRONTEND-152.S2 — Same revision needs no request
- **WHEN** A and B are both Rev.02
- **THEN** "Nothing to compare" is shown and no diff request is made

### Requirement: WEB-FRONTEND-153 — The viewport overlays the difference in 3D
While the panel has a diff, the viewport SHALL draw B's parts plus A's removed parts, outlined by status: added solid `--diff-added`, removed dashed `--diff-removed`, modified dotted `--diff-modified`; unchanged parts are drawn muted. The pattern SHALL carry the meaning without colour (distinguishable in grayscale). Closing the panel SHALL restore the normal view. The overlay SHALL be a pure function of `{parts of A, parts of B, diff}`.

#### Scenario: WEB-FRONTEND-153.S1 — Status maps to pattern and colour
- **WHEN** the overlay model is computed for a diff with one added, one removed, one modified and one unchanged part
- **THEN** the four parts get the outline styles solid, dashed, dotted and none, and distinct `--diff-*` colour tokens for the first three

#### Scenario: WEB-FRONTEND-153.S2 — Closing the panel clears the overlay
- **WHEN** the History panel is closed
- **THEN** the viewport receives no overlay

### Requirement: WEB-FRONTEND-154 — The What-changed card
The card SHALL state, as text, the counts of added, removed and modified parts, list their ids (modified with the changed fields), show the verdict pill of B's report and "N requirements preserved" (the diff's `requirements_preserved`; the line is omitted when it is `null`).

#### Scenario: WEB-FRONTEND-154.S1 — Card content
- **WHEN** the diff has 1 added, 1 removed, 2 modified and `requirements_preserved` 3
- **THEN** the card reads "1 added", "1 removed", "2 modified", lists the ids and fields, and shows "3 requirements preserved"

#### Scenario: WEB-FRONTEND-154.S2 — Unknown requirements count is omitted
- **WHEN** `requirements_preserved` is `null`
- **THEN** no requirements line is rendered

### Requirement: WEB-FRONTEND-155 — Restore from the panel
Each row SHALL have **Restore** with the semantics of WEB-FRONTEND-063 (the panel stays open and its list refreshes where the popover would close): success adopts the new revision, refetches verification and announces "Restored from Rev.NN as Rev.MM"; failure shows a `role="alert"` message and keeps the current revision; buttons are disabled while pending.

#### Scenario: WEB-FRONTEND-155.S1 — Restore adopts the new revision
- **WHEN** Restore is activated on Rev.01 in the panel and the backend answers revision 4
- **THEN** `restoreRevision(projectId, 1)` was called once, the current revision is Rev.04 and the list shows a new top row

#### Scenario: WEB-FRONTEND-155.S2 — Failed restore changes nothing
- **WHEN** the restore request fails with 409
- **THEN** a `role="alert"` message shows the backend text and the current revision is unchanged
