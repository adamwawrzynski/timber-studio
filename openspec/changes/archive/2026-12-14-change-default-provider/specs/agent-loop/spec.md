## ADDED Requirements

### Requirement: AGENT-LOOP-060 — Default provider is a real one
When `TIMBER_PROVIDER` is unset or empty (after `.env` is loaded), `create_default_app()` SHALL choose `openai` if `OPENAI_API_KEY` is
set, else `anthropic` if `ANTHROPIC_API_KEY` is set, else `openai`. It SHALL NOT choose `scripted` by default. An explicit non-empty
`TIMBER_PROVIDER` SHALL always win, including `scripted`, which remains available as an offline demo provider.

#### Scenario: AGENT-LOOP-060.S1 — No provider and no key
- **WHEN** neither `TIMBER_PROVIDER` nor any API key is set
- **THEN** `/api/config` reports provider `openai` with `has_key` false

#### Scenario: AGENT-LOOP-060.S2 — Only an Anthropic key
- **WHEN** `TIMBER_PROVIDER` is unset and only `ANTHROPIC_API_KEY` is set
- **THEN** `/api/config` reports provider `anthropic` with `has_key` true

#### Scenario: AGENT-LOOP-060.S3 — Both keys prefer OpenAI
- **WHEN** `TIMBER_PROVIDER` is unset and both `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` are set
- **THEN** `/api/config` reports provider `openai` with `has_key` true

#### Scenario: AGENT-LOOP-060.S4 — An empty provider counts as unset
- **WHEN** `TIMBER_PROVIDER` is the empty string and only `ANTHROPIC_API_KEY` is set
- **THEN** `/api/config` reports provider `anthropic`

#### Scenario: AGENT-LOOP-060.S5 — An explicit provider wins
- **WHEN** `TIMBER_PROVIDER=anthropic` and only `OPENAI_API_KEY` is set
- **THEN** `/api/config` reports provider `anthropic` with `has_key` false

### Requirement: AGENT-LOOP-061 — No demo output without a key
With the default provider selection and no API key, starting a run SHALL end it with `run.finished(failed, error="ProviderUnavailable")`
and SHALL create no revision, so no scripted trace or answer is ever produced implicitly.

#### Scenario: AGENT-LOOP-061.S1 — A keyless default run fails and designs nothing
- **WHEN** the app is created with no provider and no key, a project is created, and a run is started
- **THEN** the run ends `failed` with error `ProviderUnavailable`, no event is a `step.started`, and the project has no current revision

## MODIFIED Requirements

### Requirement: AGENT-LOOP-011 — Default composition
`src/app.py` SHALL expose `create_default_app()` returning `create_app(...)` (from `add-backend-api`) configured from the
environment: `TIMBER_PROVIDER` (`anthropic`, `openai` or the offline demo `scripted`, chosen as AGENT-LOOP-060 describes), `TIMBER_MODEL`, `TIMBER_DB` (default `data/timber.db`),
`ANTHROPIC_API_KEY`, with the runner built by `make_runner` from a provider factory for the selected provider. The provider is
constructed lazily inside the runner at run time, not at app startup; a `ProviderUnavailable` error raised then (for example a
missing key) SHALL be caught by the runner and end the run with `run.finished(failed, error="ProviderUnavailable")`. The app SHALL
start without any API key; with provider `anthropic` and no key, `/api/config` SHALL report `has_key=false`, and no key material or
exception message SHALL appear in events or responses. The module SHALL be launchable with
`uvicorn src.app:create_default_app --factory`.

#### Scenario: AGENT-LOOP-011.S1 — Explicit scripted app runs end to end over HTTP
- **WHEN** a client creates a project on `create_default_app()` with `TIMBER_PROVIDER=scripted` (temporary database), posts a message to `/api/projects/{id}/runs`, and reads the finished run's events
- **THEN** the events start with the backend's `run.started`, contain paired `step.started`/`step.finished`, at least one `revision.created`, an `assistant.message`, and end with `run.finished` status `completed`, and `GET /api/projects/{id}` returns a `current_revision` containing the created parts

#### Scenario: AGENT-LOOP-011.S2 — Anthropic provider without a key fails cleanly
- **WHEN** the app is created with provider `anthropic` and no `ANTHROPIC_API_KEY`, and a run is started
- **THEN** the app started normally, `/api/config` returned `has_key=false`, and the run ends with `run.finished(failed)` whose `error` is `ProviderUnavailable` and whose payload and all stored events contain no key material and no exception message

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
- **THEN** `create_default_app()` returns an app that reports the provider chosen by the default selection (AGENT-LOOP-060), here `openai` with `has_key` false

#### Scenario: AGENT-LOOP-050.S4 — `TIMBER_ENV_FILE` names another file; empty means unset
- **WHEN** `TIMBER_ENV_FILE` points at a file that sets `TIMBER_PROVIDER=openai`, `TIMBER_MODEL=` (empty) and `OPENAI_API_KEY=` (empty), while the working directory's own `.env` sets `TIMBER_PROVIDER=anthropic`
- **THEN** `/api/config` reports provider `openai` with `has_key` false, and a run started on it reports the default OpenAI model in `run.started`
