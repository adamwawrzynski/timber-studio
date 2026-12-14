## 1. OpenAI provider (AGENT-LOOP-020)

- [x] 1.1 Add `openai` optional extra and dev dependency; `command uv lock`
- [x] 1.2 Tests S1-S3 (RED), then `src/agent/providers/openai.py` (GREEN)

## 2. Composition (AGENT-LOOP-021)

- [x] 2.1 Widen provider `Literal` in `Settings` and `RunStartedPayload`; `has_key` for openai
- [x] 2.2 `create_default_app` accepts `openai`; tests S1-S3 (retarget the old "unknown provider" test away from `openai`)

## 3. Docs and check

- [x] 3.1 Note in `docs/design/event-contract.md` and `scripts/dev.sh` usage
- [x] 3.2 Optional `integration` live smoke test (skipped without `OPENAI_API_KEY`)
- [x] 3.3 pytest, pyrefly, `uv lock --check`, requirement coverage, `openspec validate --strict`
