## Why

UI plan Phase 1.2 (risk from `final-plan.md` §28): the viewport still draws boxes from the parts JSON, but the backend already exports a deterministic GLB per revision whose node name is the `part_id`. Selection, diff, collisions and focus all depend on that mapping, so it has to be proven in the browser before more is built on it.

## What Changes

- The viewport loads `GET /api/projects/{id}/revisions/{n}/model.glb` for the displayed revision, parses it with three's `GLTFLoader`, and maps each top-level node name to a `part_id` for click selection and hover.
- Hover and selected styling follow MASTER "3D viewport" (`--hover` 1 px outline, `--sel` thick outline).
- The boxes renderer stays as the fallback: while the GLB loads, and permanently for a revision whose endpoint answers 503 (or fails) — with no error callout.
- The revision cross-fade (`useRevisionTransition`) works for GLB layers.
- GLBs are cached per `(project, revision number)` (immutable); failures are not cached.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `web-frontend`: GLB-driven viewport with box fallback (WEB-FRONTEND-110..113)

## Impact

`web/src/viewport/**` (new `modelCache.ts`, `useRevisionModel.ts`, `GlbScene.tsx`, `ModelLayer.tsx`), `Viewport.tsx`, `App.tsx` (passes project id and revision number), fixture `web/src/api/fixtures/model.3-parts.glb`. No backend change. Existing `selection.test.tsx` and `Viewport.test.tsx` must stay green.
