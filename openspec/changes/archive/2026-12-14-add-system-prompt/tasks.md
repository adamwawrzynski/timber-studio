## 1. Providers (AGENT-LOOP-040)

- [x] 1.1 Tests S1-S2 (RED), then `OpenAIProvider(system=...)` sends a leading `system` message only when set

## 2. Composition (AGENT-LOOP-041)

- [x] 2.1 Tests S1-S3 (RED), then `create_default_app` passes `SYSTEM_PROMPT` to the Anthropic and OpenAI factories

## 3. Prompt content (AGENT-LOOP-042, 043)

- [x] 3.1 Tests for the pinned phrases (RED), then rewrite `src/agent/prompts.py`

## 4. Check

- [x] 4.1 pytest, pyrefly, ruff, requirement coverage `--change add-system-prompt`, `openspec validate --strict`
