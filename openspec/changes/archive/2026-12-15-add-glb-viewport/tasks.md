## 1. Model loading (WEB-FRONTEND-110.S1, 112)

- [x] 1.1 Generate fixture `web/src/api/fixtures/model.3-parts.glb` from the backend `export_glb`; failing tests `[WEB-FRONTEND-110.S1]`, `[WEB-FRONTEND-112.S1-S2]`; implement `viewport/modelCache.ts` (`loadRevisionModel`, fetch + `GLTFLoader.parse`, cache by project+revision, no failure caching, 503 -> null)

## 2. Rendering (WEB-FRONTEND-110.S2-S3, 111, 113)

- [x] 2.1 Failing tests `[WEB-FRONTEND-110.S2-S3]`, `[WEB-FRONTEND-113.S1]`; implement `viewport/GlbScene.tsx` (clone, node -> part id click, hover/selected outline, opacity, non-interactive)
- [x] 2.2 Failing tests `[WEB-FRONTEND-111.S1-S2]`; `useRevisionModel` + `ModelLayer` (boxes while loading/on failure, GLB when ready); wire `Viewport` / `App` (project id + revision number), generalise `useRevisionTransition`
- [x] 2.3 Existing `selection.test.tsx`, `Viewport.test.tsx`, `reducedMotion.test.tsx` stay green

## 3. Verify

- [x] 3.1 `pnpm test`, `pnpm typecheck`, `pnpm lint`, requirement coverage clean
