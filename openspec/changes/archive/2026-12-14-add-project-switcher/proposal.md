## Why

After a restart the web app shows the previous conversation: the project id stays in `localStorage` (WEB-FRONTEND-002) and the whole history comes back from SQLite. The user wants a clean start ("tabula rasa") and a way to pick between projects or start a new one. `docs/design/ux-spec.md` §3 puts "Your projects" and "new project" on the Start screen; this slice has no Start screen, so the same two actions live in the top bar.

## What Changes

- On load the app never shows a previous conversation. It reuses the stored project id only when that project has no messages (so a reload does not litter the backend with empty projects); a stored project with messages or an unknown (404) one is replaced by a new project.
- The project name in the top bar becomes a button that opens a "Projects" menu: "New project" first, then the existing projects (name, last activity, message count), newest activity first, the current one marked. Arrow keys, Home/End, Escape and click-outside work as in a standard menu; items are at least 44 px high.
- Choosing a project opens it (messages, run cards, current revision, parts) and stores its id; "New project" creates one and shows the empty chat with the welcome block. Switching never cancels a run, but the old project's stream, status and revisions cannot affect the project now shown.
- `api/client.ts` gains `listProjects()` for `GET /api/projects` (built concurrently in the backend).

Modified requirements (quoted in the delta): WEB-FRONTEND-002 (project bootstrap: "reuse the project id stored in `localStorage` when it exists" no longer holds) and WEB-FRONTEND-008 ("After a reload the app SHALL rebuild run cards…" now applies when a project is opened).

Not in this change: routing or deep links, rename/delete/archive of projects, a Start screen, search or pagination of the list.

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `web-frontend`: adds WEB-FRONTEND-050..051; modifies WEB-FRONTEND-002 (S2 rewritten, S4 added) and WEB-FRONTEND-008 (wording of the reload sentence and of S2).

## Impact

- `web/src`: `state/useProject.ts` (bootstrap rule, `openProject`, `newProject`, `listProjects`, stale-result guards), `components/ProjectMenu.tsx` + `ProjectMenu.css` (new), `components/TopBar.tsx/.css`, `App.tsx` (reset of selection/drawer/draft on project change), `api/{client,types}.ts`, `api/fixtures`, `components/Chat/{testApi,testHarness}`, `i18n/en.ts`; tests in `state/useProject.test.tsx`, `components/ProjectMenu.test.tsx` (new) and the existing tests that relied on restoring the stored project.
- Backend: `GET /api/projects` (separate fork, response `[{id, name, created_at, updated_at, message_count, revision_count}]`).
