## Decisions

- `Chat` takes an optional `welcome?: { onPick(text) }`. It renders the block after the (empty) conversation list when `transcript` is empty. `App` passes it only once the project is loaded, so nothing flashes while loading, and wires `onPick` to the existing `draft` state used by "Ask about this" (WEB-FRONTEND-020): same focus and replace-the-text behaviour, nothing is sent.
- `ComposerProps.placeholder?` overrides the default placeholder; `App` sets it while the transcript is empty.
- The capability line is written for this slice only. It says photos and links are not supported yet instead of repeating the design doc's "Add photos or links", which would promise a feature that does not exist.
- Examples are full prompts (the chip label is the text that lands in the composer). The scripted demo provider ignores the text; a live provider designs from it.
- No new layout region, no animation, so `prefers-reduced-motion` needs nothing. Chips reuse the existing 44 px control size and the global `:focus-visible` rule.
