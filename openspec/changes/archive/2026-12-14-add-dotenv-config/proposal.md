## Why

The app is configured only through process environment variables, so trying a provider means retyping
`TIMBER_PROVIDER=... OPENAI_API_KEY=... scripts/dev.sh` every time, and the settings are undocumented. A `.env` file is the
usual way to keep a local test key and a few switches next to the project, out of git.

## What Changes

- `python-dotenv` becomes a core dependency; `create_default_app()` loads `.env` (cwd, or the file named by `TIMBER_ENV_FILE`)
  without overriding variables already set in the real environment.
- Run budget limits become configurable: `TIMBER_MAX_ITERATIONS`, `TIMBER_MAX_TOOL_CALLS`.
- `TIMBER_VERIFY` and `TIMBER_WARMUP` accept `on`/`off` and reject anything else at startup.
- Empty values count as unset. Invalid values fail startup with an error naming the variable and never echoing any value.
- `.env.example` documents every variable; README gets a short "Configuration" section; `scripts/dev.sh` header points at it.

Non-goals: a settings UI, per-provider model variables, hot reload of `.env`, secrets managers.
