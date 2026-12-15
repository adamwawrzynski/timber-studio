## Why
The agent forgets everything about the user between projects: a user who always builds in oak with only hand tools has to say so again in every project. `docs/plans/final-plan.md` §16 names this "User memory" (aesthetic preferences, available materials and tools, experience level, budget). Project requirements (`REQ-xxx`) cover one project; this change adds the cross-project layer, learned from past conversations but only ever applied after the user approves it.

It is the first layer of the wider context goal (brief built from state, short message window, trimmed tool results). The other layers are separate changes.

## What Changes
- New persistent entity `Preference` (`PREF-001`, …): global to the installation, not tied to a project, with `text`, `category`, `source` (`user` | `inferred`), `status` (`confirmed` | `proposed`) and `evidence` (project id + user message id).
- CRUD + confirm HTTP API under `/api/preferences`.
- Agent tool `get_preferences` (read-only; returns confirmed preferences only). The agent has **no** tool to write preferences: references are untrusted input and must not be able to plant global memory.
- Every run gets a brief: the runner prepends up to 15 confirmed preferences (most recently updated first) to the user message, with a pointer to `get_preferences` when more exist.
- After a run completes, a cheaper model reads the recent conversation and proposes candidates. Candidates are deduplicated against every stored preference (including removed ones). A statement the user made outright is stored `source=user`, `confirmed`; anything the model inferred is stored `source=inferred`, `proposed` and has no effect until the user confirms it.
- System prompt rules: a project requirement beats a preference; name the `PREF-xxx` id when a preference shaped the answer; proposed preferences do not exist for the agent.
- Config: `TIMBER_PREFERENCE_LEARNING=on|off` (default on), `TIMBER_PREFERENCE_MODEL` (model used for extraction).

### Non-goals
- No web panel in this change (confirming is done through the API; a `PreferencesPanel` mirroring `RequirementsPanel` is the natural follow-up).
- No per-user accounts: the app is single-user and local, so "global" means "per installation".
- No tool-result trimming, rolling summary or message window (other layers of the context goal).
- No semantic/embedding dedupe: normalised-text equality plus the model being shown existing preferences.

## Capabilities
### New Capabilities
- `preferences`: PREFERENCES-001..006.

### Modified Capabilities
None. The loop (`run_agent`) and the existing specs are untouched; the brief is composed in the runner and the prompt gains a section covered by PREFERENCES-004.

## Impact
New: `src/domain/preferences.py`, `src/store/preferences.py`, `src/api/preferences_routes.py`, `src/agent/preference_tools.py`, `src/agent/preference_learning.py`. Touched: `src/store/sqlite.py` (table + `store.preferences`), `src/api/app.py` (router), `src/agent/runner.py` (brief + post-run hook), `src/agent/prompts.py`, `src/app.py` (wiring + env switches). No ADR: all requirements are ADDED.
