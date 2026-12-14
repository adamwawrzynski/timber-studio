## 1. Welcome, examples, placeholder (WEB-FRONTEND-040..043)

- [x] 1.1 Tests (RED), all in a `welcome` block of `App.test.tsx` (the Viewport is stubbed there)
- [x] 1.2 Impl: i18n strings (`welcome.*`, `composer.placeholder.empty`, new `viewport.empty` text), `Welcome.tsx`, `Chat` `onPickExample` prop, `ComposerProps.placeholder`, `.welcome*` styles, `App` wiring (project loaded, `setDraft`)
- [x] 1.3 Update `[WEB-FRONTEND-009.S2]` in `viewport/Viewport.test.tsx` to the new empty text (MODIFIED requirement)

## 2. Verify

- [x] 2.1 vitest, `tsc --noEmit`, eslint, `vite build`, `scripts/check_requirement_coverage.py --change add-chat-welcome`, `openspec validate add-chat-welcome --strict`
