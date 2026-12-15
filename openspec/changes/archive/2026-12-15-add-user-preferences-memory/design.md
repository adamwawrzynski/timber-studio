## Context
`run_agent` starts every run from the single user message; continuity across runs lives in project state. There is no user/account concept (single local user), so "user memory" is installation-global.

## Decisions
- **Own capability, no loop change.** The brief is composed in `make_runner` (it rewrites `user_message` before calling `run_agent`), so `agent-loop` stays untouched and no spec is MODIFIED (no ADR).
- **Read-only tool, no write tool.** Writes go through the user (API) or the post-run extractor. References are untrusted (see the references capability); an agent write tool would let injected content plant memory that affects every future project.
- **Extractor as a port.** `PreferenceExtractor.extract(transcript, existing) -> list[Candidate]` is a `Protocol`; the LLM-backed implementation drives a provider with a single forced-style tool `propose_preferences` (same `LLMProvider` abstraction, own system prompt, own model). Tests use a fake extractor; the LLM adapter is tested with `ScriptedProvider`/fake provider turns.
- **Deterministic guards around the model.** Evidence must be a user message of the transcript; dedupe is by normalised text against all stored rows (soft-deleted too, so a rejected preference does not come back); the model also sees the existing list to avoid near-duplicates. `shortcut: text-equality dedupe only, upgrade to embeddings if near-duplicates pile up.`
- **Explicit vs inferred is the model's call (`explicit` flag)**, enforced by what it can do: explicit → `source=user`/`confirmed`, otherwise `proposed`. The user can always edit or delete. Risk accepted: the model may over-claim "explicit"; mitigated by evidence being shown to the user and delete being one call.
- **Detached task.** Extraction runs as an `asyncio` task started by the runner after `run_agent` returns `completed`, so the run's events and status are never delayed by it; references to the tasks are kept to avoid garbage collection.
- **Brief cap 15, recency order.** A fixed small cap keeps the brief cheap; the rest is on demand via `get_preferences` (progressive disclosure, §16).

## Risks
- A wrong confirmed-by-extractor preference misleads every project until deleted → evidence + API delete; panel in the follow-up change.
- Extraction costs one extra cheap call per completed run → switchable.
