## Decisions

**Selection order** after `.env` is loaded and empty values are treated as unset: explicit `TIMBER_PROVIDER`; else OpenAI key
present; else Anthropic key present; else `openai`. OpenAI is the fallback because it is the provider the project documents for
testing, and a keyless `openai` makes `/api/config` report `has_key=false`, which already disables the composer and shows the
no-key callout.

**No silent demo.** No branch of the default selection returns `scripted`.

**Tests.** The existing tests that relied on the implicit demo set `TIMBER_PROVIDER=scripted` explicitly.

**Spec edits.** AGENT-LOOP-011 (the list of providers and the "scripted by default" wording) and AGENT-LOOP-050.S3 (which asserted
the scripted default) are MODIFIED with the same IDs.
