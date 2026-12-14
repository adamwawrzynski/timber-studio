## ADDED Requirements

### Requirement: AGENT-LOOP-050 — Settings from environment and `.env`
`create_default_app()` SHALL load a dotenv file before reading its settings, using `python-dotenv` without overriding: the file is
the one named by the real environment variable `TIMBER_ENV_FILE`, else `.env` in the current working directory. A variable that is
set to a non-empty value in the real environment SHALL win over the same variable in the file. A missing file SHALL NOT be an
error. A variable set to the empty string (in the environment or the file) SHALL be treated as unset.

#### Scenario: AGENT-LOOP-050.S1 — Values from `.env` are used
- **WHEN** the working directory holds a `.env` with `TIMBER_PROVIDER=openai` and `OPENAI_API_KEY=<value>`, neither is set in the real environment, and `create_default_app()` is called
- **THEN** `/api/config` reports provider `openai` with `has_key` true and the response does not contain the key

#### Scenario: AGENT-LOOP-050.S2 — The real environment wins over `.env`
- **WHEN** `.env` says `TIMBER_PROVIDER=openai` while the real environment sets `TIMBER_PROVIDER=anthropic`
- **THEN** `/api/config` reports provider `anthropic`

#### Scenario: AGENT-LOOP-050.S3 — A missing `.env` is fine
- **WHEN** there is no `.env` in the working directory and no `TIMBER_ENV_FILE`
- **THEN** `create_default_app()` returns an app that reports the default provider `scripted`

#### Scenario: AGENT-LOOP-050.S4 — `TIMBER_ENV_FILE` names another file; empty means unset
- **WHEN** `TIMBER_ENV_FILE` points at a file that sets `TIMBER_PROVIDER=openai`, `TIMBER_MODEL=` (empty) and `OPENAI_API_KEY=` (empty), while the working directory's own `.env` sets `TIMBER_PROVIDER=anthropic`
- **THEN** `/api/config` reports provider `openai` with `has_key` false, and a run started on it reports the default OpenAI model in `run.started`

### Requirement: AGENT-LOOP-051 — Run budget from the environment
`create_default_app()` SHALL build the runner's `Budget` from one variable per `Budget` field, named `TIMBER_<FIELD>` in upper case
(`TIMBER_MAX_ITERATIONS`, `TIMBER_MAX_TOOL_CALLS`); a variable that is unset or empty SHALL leave the field at its default. A value that
is not a positive integer SHALL fail startup with a `ValueError` that names the variable and does not contain the value.

#### Scenario: AGENT-LOOP-051.S1 — Budget limits are applied
- **WHEN** `TIMBER_MAX_ITERATIONS=3` and `TIMBER_MAX_TOOL_CALLS` is unset
- **THEN** the runner is built with a budget of 3 iterations and the default tool-call limit

#### Scenario: AGENT-LOOP-051.S2 — An invalid budget value fails startup
- **WHEN** `TIMBER_MAX_TOOL_CALLS=abc` (or `0`) while an API key is set
- **THEN** `create_default_app()` raises `ValueError` naming `TIMBER_MAX_TOOL_CALLS`, and the message contains neither the value nor the key

### Requirement: AGENT-LOOP-052 — On/off switches
`TIMBER_VERIFY` and `TIMBER_WARMUP` SHALL accept `on` or `off` (case-insensitive); unset or empty means `on`. Any other value SHALL
fail startup with a `ValueError` naming the variable and not containing the value.

#### Scenario: AGENT-LOOP-052.S1 — An unknown switch value fails startup
- **WHEN** `TIMBER_VERIFY=maybe`
- **THEN** `create_default_app()` raises `ValueError` naming `TIMBER_VERIFY` and not containing `maybe`

#### Scenario: AGENT-LOOP-052.S2 — Switch values are case-insensitive
- **WHEN** `TIMBER_VERIFY=OFF` and `TIMBER_WARMUP=Off`
- **THEN** the runner is built without a completion gate and no warm-up thread is started

### Requirement: AGENT-LOOP-053 — Default and overridden chat model
The model SHALL be `TIMBER_MODEL` when set to a non-empty value, else the provider's default: `claude-sonnet-5-5` for `anthropic`
and `gpt-4.1-mini` for `openai`. The chosen model SHALL be reported in `run.started`.

#### Scenario: AGENT-LOOP-053.S1 — Anthropic default model
- **WHEN** `TIMBER_PROVIDER=anthropic`, `TIMBER_MODEL` unset, a run is started
- **THEN** `run.started` reports model `claude-sonnet-5-5`

#### Scenario: AGENT-LOOP-053.S2 — OpenAI default model
- **WHEN** `TIMBER_PROVIDER=openai`, `TIMBER_MODEL` unset, a run is started
- **THEN** `run.started` reports model `gpt-4.1-mini`

#### Scenario: AGENT-LOOP-053.S3 — `TIMBER_MODEL` overrides the default
- **WHEN** `TIMBER_PROVIDER=openai` and `TIMBER_MODEL=gpt-4.1`
- **THEN** `run.started` reports model `gpt-4.1`

### Requirement: AGENT-LOOP-054 — Config errors never echo secrets
No startup error produced by reading the settings SHALL contain the value of any API key or of the offending variable.

#### Scenario: AGENT-LOOP-054.S1 — A bad setting next to a key does not leak the key
- **WHEN** `OPENAI_API_KEY` holds a recognisable value and `TIMBER_MAX_ITERATIONS=-1`
- **THEN** the `ValueError` from `create_default_app()` names `TIMBER_MAX_ITERATIONS` and does not contain the key value
