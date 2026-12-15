# settings Specification

## Purpose
TBD - created by archiving change add-settings-byok. Update Purpose after archive.
## Requirements
### Requirement: SETTINGS-001 — Runtime settings are readable, bounded and persisted without secrets
`GET /api/settings` SHALL return `{provider, model, max_iterations, max_tool_calls, autonomy, detail_level, keys, key_status, ceilings}` where `keys` maps `anthropic` and `openai` to `none`, `environment` or `memory`. `PATCH /api/settings` SHALL update any of `provider` (`anthropic`, `openai`), `model` (non-blank, ≤ 100 chars), `max_iterations` (1–64), `max_tool_calls` (1–200), `autonomy` (`agentic`, `ask`) and `detail_level` (`basic`, `advanced`, `developer`); out-of-range or unknown values SHALL return 422 and change nothing. Changing the provider SHALL reset `model` to that provider's default unless a model is given in the same request. Non-secret settings SHALL be persisted in SQLite and restored by `create_default_app` on restart; keys SHALL NOT be persisted.

#### Scenario: SETTINGS-001.S1 — Defaults and shape
- **WHEN** settings are read from a freshly built app
- **THEN** the response holds the env-derived provider, model, limits 8 and 20, autonomy `agentic`, detail level `basic`, key states per provider and the ceilings 64 and 200

#### Scenario: SETTINGS-001.S2 — Patch validates bounds
- **WHEN** a patch sets `max_iterations` to 0, another sets `autonomy` to `yolo`, and a valid patch sets `max_iterations` to 12 and `autonomy` to `ask`
- **THEN** the first two return 422 and leave settings unchanged and the third returns the new values

#### Scenario: SETTINGS-001.S3 — Non-secret settings survive a restart and keys do not
- **WHEN** limits and a key are set on an app backed by a database file, and a new default app is built on the same file
- **THEN** the limits are restored and the key state is `none`

### Requirement: SETTINGS-002 — A key is kept in memory only and never leaves through any output
`PUT /api/settings/keys/{provider}` with `{api_key}` SHALL store the key in the process memory, return 204 and respond 422 with a field-level `detail` for a key that is blank, longer than 256 characters, contains whitespace or does not start with the provider's prefix (`sk-ant-` for Anthropic, `sk-` for OpenAI), and SHALL respond 403 when the `byok` capability is off. `DELETE` SHALL remove a stored key. The key SHALL NOT appear in any HTTP response body or header, any stored event or message, any log record (including errors), the SQLite database file, or `repr()` of the settings object. A provider failure SHALL still be reported by exception class name only (AGENT-LOOP-010).

#### Scenario: SETTINGS-002.S1 — The key never appears in outputs
- **WHEN** a key is set, a run is started with a provider that fails with a message containing the key, and `/config`, `/settings`, the run's events, the messages and the captured logs are inspected
- **THEN** none of them contains the key and `repr` of the settings object does not either

#### Scenario: SETTINGS-002.S2 — The key is not written to the database
- **WHEN** a key is set on an app backed by a database file and the file's bytes are searched
- **THEN** the key is not found

#### Scenario: SETTINGS-002.S3 — Malformed keys get an inline field error
- **WHEN** keys `""`, `"sk-ant- with space"`, a 300-character key and `"abc"` are put for Anthropic
- **THEN** each returns 422 whose detail names the `api_key` field and none is stored

#### Scenario: SETTINGS-002.S4 — BYOK off refuses keys
- **WHEN** the app runs with `byok` disabled and a key is put
- **THEN** the response is 403 and the key state stays `none`

### Requirement: SETTINGS-003 — A connection test validates the key and an invalid key blocks runs
`POST /api/settings/test` SHALL build the current provider with the current key and model, send one minimal request and return `{ok: true}` or `{ok: false, reason}` where `reason` is one of `no_key`, `invalid_key`, `model_not_found`, `unreachable`, `unavailable`; the response SHALL NOT contain exception messages. After `invalid_key` the key state for that provider SHALL be `invalid`, and `POST /api/projects/{id}/runs` SHALL return 422 with a reason text until a new key is set or a test succeeds. Setting or deleting a key SHALL reset the state.

#### Scenario: SETTINGS-003.S1 — A working key tests ok
- **WHEN** the test runs with a fake provider that answers
- **THEN** the response is `{ok: true}`

#### Scenario: SETTINGS-003.S2 — A rejected key is reported by reason and blocks runs
- **WHEN** the test runs with a fake provider that raises an authentication error carrying the key in its message, then a run is started
- **THEN** the test response is `{ok: false, reason: "invalid_key"}` without the key and the run start returns 422

#### Scenario: SETTINGS-003.S3 — A new key clears the invalid state
- **WHEN** a new valid-looking key is put after an invalid test result
- **THEN** a run can be started again

### Requirement: SETTINGS-004 — Capability flags are served by /config and enforced by the backend
`GET /api/config` SHALL keep `provider` and `has_key` and add `model`, `key_storage` (`"memory"` when the current provider's key was set through the API, `"environment"` when it comes from the environment, else `null`), `autonomy`, `limits {max_iterations, max_tool_calls}` and `capabilities {live_agent, byok, custom_code}`. The flags SHALL come from `TIMBER_LIVE_AGENT` (default on), `TIMBER_BYOK` (default on) and `TIMBER_CUSTOM_CODE` (default off). With `live_agent` off, `POST /api/projects/{id}/runs` SHALL return 403.

#### Scenario: SETTINGS-004.S1 — Config shape and key storage
- **WHEN** config is read with an environment key, then after a key was put through the API
- **THEN** `key_storage` is `environment` first and `memory` after, and `capabilities` holds the three flags

#### Scenario: SETTINGS-004.S2 — live_agent off blocks runs
- **WHEN** the app runs with `live_agent` off and a run is started
- **THEN** the response is 403 and no run is created

### Requirement: SETTINGS-005 — Autonomy "ask" is enforced by the harness
`guard_tools` SHALL wrap the mutating tools (`add_part`, `remove_part`, `add_requirement`, `update_requirement`, `set_reference_interpretation` and any name in `MUTATING_TOOLS`). With autonomy `ask`, a wrapped tool SHALL fail with a tool error starting `approval_required:` and perform no change (no revision) unless the project has an approval bound to the current run. `POST /api/projects/{id}/approvals` SHALL create one approval (201); the first guarded call of the next run SHALL bind it to that run, later calls in that run SHALL pass, and a run started after that SHALL be blocked again. Read-only tools and autonomy `agentic` SHALL never be blocked.

#### Scenario: SETTINGS-005.S1 — Ask mode blocks a mutation and creates no revision
- **WHEN** autonomy is `ask` and the agent calls `add_part`
- **THEN** the step finishes with an error starting `approval_required:` and no revision exists

#### Scenario: SETTINGS-005.S2 — An approval covers exactly one run
- **WHEN** an approval is granted, then a run adds a part twice, then a second run adds a part
- **THEN** both additions of the first run succeed and the second run is blocked

#### Scenario: SETTINGS-005.S3 — Reads and agentic mode are never blocked
- **WHEN** autonomy is `ask` and the agent calls `get_project_summary`, and autonomy is `agentic` and it calls `add_part`
- **THEN** both succeed

### Requirement: SETTINGS-006 — Budget limits apply to every new run and can be raised
Each new run SHALL use `max_iterations` and `max_tool_calls` from the live settings at its start. `POST /api/settings/budget/raise` SHALL double both limits capped at the ceilings and return the new limits; at the ceiling it SHALL return them unchanged with `raised: false`. `GET /api/settings/models` SHALL list, per provider, models `{id, label, vision, tool_calling, approx_usd_per_iteration}` and the provider default; a model name that is not in the catalog SHALL still be accepted by `PATCH /settings` and shown without capability notes.

#### Scenario: SETTINGS-006.S1 — A run uses the limit set before it started
- **WHEN** `max_iterations` is set to 1 and a run is started with a provider that always calls a tool
- **THEN** the run ends with status `budget_exceeded` after one provider turn

#### Scenario: SETTINGS-006.S2 — Raising doubles up to the ceiling
- **WHEN** the limits are 8 and 20 and raise is called, then repeatedly until the ceiling
- **THEN** the first response is 16 and 40 with `raised: true` and the last is 64 and 200 with `raised: false`

#### Scenario: SETTINGS-006.S3 — The model catalog carries capability notes
- **WHEN** the catalog is read
- **THEN** each provider lists its default model and models with `vision`, `tool_calling` and a cost estimate

### Requirement: SETTINGS-007 — The Settings panel configures the agent honestly
The web app SHALL open a Settings panel in place of the chat from a top-bar button, with "Back to chat". It SHALL offer provider, model (with capability notes: vision, tool calling), API key (password field; never shown back), budget per run with the cost estimate labelled "estimate", autonomy (Agentic / Ask before changes), detail level and a "Test connection" button. A rejected key SHALL show an inline error attached to the key field (`aria-describedby`, `role="alert"`). The sentence about key storage SHALL be selected from `/config.key_storage`: for `memory` it says the key is kept in the backend's memory and never written to disk, for `environment` that the key comes from the server environment, and no "never saved" claim is shown otherwise.

#### Scenario: SETTINGS-007.S1 — Fields show current values and model notes
- **WHEN** the panel renders with settings and a catalog entry that supports vision and tool calling
- **THEN** provider, model, limits, autonomy and detail level show their current values and the model's capability notes are listed as text

#### Scenario: SETTINGS-007.S2 — Saving sends a patch and a key goes through the key endpoint
- **WHEN** the user changes the budget and autonomy, enters a key and saves
- **THEN** the client sends one settings patch with those fields and one key request, and the key field is cleared afterwards

#### Scenario: SETTINGS-007.S3 — A rejected key is an inline error
- **WHEN** the key request fails with 422 "api_key: must start with sk-ant-"
- **THEN** the error shows inside an element with `role="alert"` that is referenced by the key field's `aria-describedby`

#### Scenario: SETTINGS-007.S4 — Key-storage copy follows the server
- **WHEN** `key_storage` is `memory`, `environment` and `null`
- **THEN** the panel shows the memory sentence, the environment sentence and no storage claim respectively

#### Scenario: SETTINGS-007.S5 — Test connection reports the result
- **WHEN** the user presses "Test connection" and the API returns `{ok: false, reason: "invalid_key"}`
- **THEN** a status message with the invalid-key text is shown and the key is not displayed

### Requirement: SETTINGS-008 — The chat shows the budget, asks for approval and raises the limit through the backend
The chat SHALL show a budget meter ("Tool calls 3 / 20" for the active or latest run, from the steps and the live limit) with a visible text value and a progressbar role. When a run's step failed with `approval_required:`, an approval callout SHALL offer "Approve and continue", which calls the approvals endpoint and then sends a continuation message. The budget-reached callout's "Raise limit" SHALL call `POST /settings/budget/raise` and then continue the run; it SHALL be named "Raise limit" and "Stop here" SHALL dismiss the callout.

#### Scenario: SETTINGS-008.S1 — Meter shows used and limit
- **WHEN** a run with three tool steps renders with a limit of 20
- **THEN** the meter reads "Tool calls 3 / 20" and exposes `aria-valuenow` 3 and `aria-valuemax` 20

#### Scenario: SETTINGS-008.S2 — Approval callout grants and continues
- **WHEN** a run has an `approval_required:` step error and the user presses "Approve and continue"
- **THEN** the approvals endpoint is called, then a message is sent

#### Scenario: SETTINGS-008.S3 — Raise limit goes through the backend
- **WHEN** the budget callout's "Raise limit" is pressed
- **THEN** the raise endpoint is called before the continuation message is sent

### Requirement: SETTINGS-009 — The UI follows the capability flags
With `live_agent` off the composer SHALL be disabled and a status message SHALL explain that this deployment replays recorded runs only. With `byok` off the Settings panel SHALL hide the key field and explain that the key is managed by the server. With `custom_code` off the Settings panel SHALL list "Custom code: off in this deployment". Flags that are on SHALL change nothing.

#### Scenario: SETTINGS-009.S1 — live_agent off disables the composer with an explanation
- **WHEN** the app loads a config with `live_agent: false`
- **THEN** the composer is disabled and the explanation is shown

#### Scenario: SETTINGS-009.S2 — byok off hides the key field
- **WHEN** the Settings panel renders with `byok: false`
- **THEN** there is no key field and the server-managed explanation is shown

#### Scenario: SETTINGS-009.S3 — custom_code off is explained
- **WHEN** the Settings panel renders with `custom_code: false`
- **THEN** the "Custom code: off in this deployment" line is shown
