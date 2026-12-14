## 1. Foundations

- [x] 1.1 `api/types.ts` `ProjectSummary`, `api/client.ts` `listProjects`, fixtures `projectList`, `fakeApi.listProjects`, i18n strings (`menu.*`)

## 2. Bootstrap and switching (WEB-FRONTEND-002, 008, 051)

- [x] 2.1 Tests (RED): `[WEB-FRONTEND-002.S2]` (empty stored project reused), `[WEB-FRONTEND-002.S4]`, `[WEB-FRONTEND-051.S1..S4]`; adapt `[WEB-FRONTEND-008.S2..S4]` and the tests that relied on restoring a stored project with history to open it through `openId`
- [x] 2.2 Impl: `useProject` (bootstrap rule, `openProject`, `newProject`, `listProjects`, stale guards), `App` reset on project change and `projectId` prop

## 3. Menu (WEB-FRONTEND-050)

- [x] 3.1 Tests (RED): `[WEB-FRONTEND-050.S1..S4]` in `components/ProjectMenu.test.tsx`
- [x] 3.2 Impl: `ProjectMenu.tsx/.css`, `TopBar` wiring

## 4. Verify

- [x] 4.1 vitest, `tsc --noEmit`, eslint, `vite build`, `scripts/check_requirement_coverage.py --change add-project-switcher`, `openspec validate add-project-switcher --strict`
