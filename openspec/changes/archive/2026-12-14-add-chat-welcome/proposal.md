## Why

A new project opens on an empty chat, an empty composer ("Describe a change…") and a viewport that says "Nothing designed yet". Nothing tells the user what the assistant can do here. `docs/design/ux-spec.md` (copy table, "Empty chat" and "Empty project") asks for guidance in both places.

## What Changes

- Empty chat shows a calm welcome block in the message stream: "Describe what you want to build.", one honest capability line for this slice (box-shaped boards, millimetres, design checks; photos and links are not supported yet) and three example prompts. An example prefills the composer and focuses it; it never sends.
- The composer placeholder is "Describe the furniture you want to build…" while the chat is empty, "Describe a change…" afterwards.
- The empty viewport text becomes "Your model will appear here as the agent works." (modifies WEB-FRONTEND-009.S2).

Not in this change: photo or link attachments, a Start screen, an examples gallery (the design's Start screen is a later slice).

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `web-frontend`: adds WEB-FRONTEND-040..043; modifies WEB-FRONTEND-009 (empty-state text only; the scenario IDs and the other two scenarios are unchanged).

## Impact

- `web/src`: `components/Chat/{Welcome.tsx,Chat.tsx,Composer.tsx,Chat.css}`, `App.tsx`, `i18n/en.ts`, `viewport/Viewport.test.tsx`; tests in `App.test.tsx`.
