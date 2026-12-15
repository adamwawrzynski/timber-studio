## Why
Phase 5.3 of the UI v2 plan: links and photos the user brings ("like this table") are persistent project references, not message attachments. Fetching a URL on a server is an SSRF and prompt-injection surface, so the fetch, the storage and the way content reaches the model need to be safe by construction.

## What Changes
- `Reference` entity (`REF-001`, url or uploaded image, "use for" tag) with **facts** (extracted deterministically from the source) stored separately from the agent's **interpretation** (text + confidence).
- SSRF-safe URL fetch (`src/references/fetch.py`): http/https only, ports 80/443, every address of the host validated, connection pinned to the validated address, redirects followed manually and re-validated, size/type/time limits. A refused link is stored as `blocked` with a user-visible reason.
- Image upload as a JSON base64 body (no new multipart dependency), size/type limits, magic-byte check.
- Content stored and marked `untrusted`; the agent reads it only through `get_reference`, which returns it as quoted data inside an unforgeable delimiter. Tools `list_references`, `get_reference`, `set_reference_interpretation`.
- Vision input: providers attach a reference image to the tool result when the model supports vision.
- Web: References panel replacing the chat (facts vs interpretation, confidence, untrusted badge, blocked link with reason and alternative).

## Capabilities
### New Capabilities
- `references`: entity, fetch/upload, SSRF guard, agent tools, vision input, web panel.

### Modified Capabilities
None.

## Impact
New `src/domain/references.py`, `src/store/references.py`, `src/references/` (guard, fetch, facts), `src/api/references_routes.py`, `src/agent/reference_tools.py`, `web/src/references/`; additive edits to `src/agent/providers/{anthropic,openai}.py`, `Store`, `create_app`, `create_default_app`, prompt, `pyproject.toml` (`httpx` becomes a runtime dependency; it is currently dev-only), `en.ts`, `App.tsx`, `TopBar.tsx`. No ADR: purely additive.
