## 1. Dependency and config loading

- [x] 1.1 Add `python-dotenv` to core dependencies and refresh `uv.lock`
- [x] 1.2 Write failing tests for AGENT-LOOP-050.S1-S4 and AGENT-LOOP-054.S1, then load `.env` (override=False, `TIMBER_ENV_FILE`, empty = unset) in `create_default_app()`
- [x] 1.3 Write failing tests for AGENT-LOOP-051.S1-S2 and AGENT-LOOP-052.S1-S2, then add budget variables and `on`/`off` switches
- [x] 1.4 Write tests for AGENT-LOOP-053.S1-S3 (default and overridden models)
- [x] 1.5 `tests/conftest.py`: point `TIMBER_ENV_FILE` at a missing file for every test so a developer's real `.env` never leaks in

## 2. Docs

- [x] 2.1 `.env.example`, README "Configuration" section, `scripts/dev.sh` header

## 3. Verify

- [x] 3.1 Full pytest, pyrefly, ruff, `check_requirement_coverage.py --change add-dotenv-config`, `uv lock --check`
