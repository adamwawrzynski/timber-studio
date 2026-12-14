## Why

With no configuration the app answered every message with the scripted `plant_stand` demo, a fake agent trace that looks like a real
answer. A fresh start must not show mock output: the default has to be a real provider, and when no key exists the UI should say
so (the existing "needs a model key" callout) instead of faking a run.

## What Changes

- Without `TIMBER_PROVIDER`, the provider is chosen from the keys present: `openai` if `OPENAI_API_KEY` is set, else `anthropic` if
  `ANTHROPIC_API_KEY` is set, else `openai` without a key (`has_key=false`, runs fail with `ProviderUnavailable`).
- `TIMBER_PROVIDER=scripted` still selects the offline demo explicitly. An explicit value always wins.
- Docs (`.env.example`, README, `scripts/dev.sh`) describe `scripted` as a demo provider, not the default.

Non-goals: removing the scripted provider (tests and the offline demo use it), a provider picker in the UI.
