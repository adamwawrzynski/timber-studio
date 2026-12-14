## Context

`src/app.py::create_default_app` already reads `TIMBER_PROVIDER`, `TIMBER_MODEL`, `TIMBER_DB`, the provider key,
`TIMBER_VERIFY` and `TIMBER_WARMUP` straight from `os.environ`. The only gap is a place to keep them and validation.

## Decisions

**`load_dotenv(path, override=False)`.** Real environment variables always win; `.env` only fills gaps. The path is
`TIMBER_ENV_FILE` if set, else `<cwd>/.env` (`scripts/dev.sh` runs from the project root). It is not found by walking up from
the module: an explicit, predictable path keeps tests hermetic and never picks up a stray file. A missing file is not an error
(python-dotenv returns `False`). `TIMBER_ENV_FILE` is read from the real environment only, since a `.env` cannot name itself.

**Where it runs.** At the top of `create_default_app()`, so `uvicorn --factory --reload` re-reads it on every worker restart.
`load_dotenv` writes into `os.environ`; tests that load a file register those names with `monkeypatch` first so they are removed
again.

**Empty means unset.** `FOO=` in a `.env` (or `FOO=""` in the shell) is treated like an absent variable and falls back to the
default, because `.env.example` templates commonly leave placeholders blank.

**Budget variables.** One variable per `Budget` field, named `TIMBER_<FIELD>` (`TIMBER_MAX_ITERATIONS`,
`TIMBER_MAX_TOOL_CALLS`), built by looping over `dataclasses.fields(Budget)` so a new field is picked up automatically.
Values must be positive integers.

**Validation errors** are `ValueError("<NAME> must be ...")`. They name the variable and never include its value, so a
mis-pasted key cannot leak through an error message.

**Defaults** stay where they are: `claude-sonnet-5-5` (Anthropic), `gpt-4.1-mini` (OpenAI), overridden by `TIMBER_MODEL`.
