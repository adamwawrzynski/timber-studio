## 1. Default provider

- [x] 1.1 Write failing tests for AGENT-LOOP-060.S1-S5 and AGENT-LOOP-061.S1, then change the selection in `create_default_app()`
- [x] 1.2 Set `TIMBER_PROVIDER=scripted` explicitly in the tests that relied on the old default (AGENT-LOOP-011.S1, 050.S3, VERIFY-011)
- [x] 1.3 `.env.example`, README table and `scripts/dev.sh` header

## 2. Verify

- [x] 2.1 Full pytest, pyrefly, ruff, `check_requirement_coverage.py --change change-default-provider`, `openspec validate --strict`
