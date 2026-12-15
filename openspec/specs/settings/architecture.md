# settings — Code Paths

Diagram of `src/settings/runtime.py`, `src/settings/autonomy.py`, `src/settings/redact.py`, `src/api/settings_routes.py` and the
composition in `src/app.py`, annotated with IDs from `spec.md`. Not diagrammed: the model catalog, the persistence
`SettingsStore`, `settings_view` and the web panel (SETTINGS-007..009 tests).

## `put_key` and the key lifecycle

```mermaid
flowchart TD
    S(["PUT /settings/keys/provider"]) --> A{"byok capability on?"}
    A -- no --> X(["403"])
    A -- yes --> B{"blank, over 256 chars, whitespace, or wrong prefix?"}
    B -- yes --> V(["422 api_key: ..., nothing stored"])
    B -- no --> C["redact.register(key); memory_keys[provider] = key; key_state reset"]
    C --> D(["204; key lives in process memory only"])

    X -.->|"SETTINGS-002<br/>S4 BYOK off refuses keys"| R2[["SETTINGS-002"]]
    V -.->|"SETTINGS-002<br/>S3 Malformed keys get an inline field error"| R2
    D -.->|"SETTINGS-002<br/>S1 The key never appears in outputs, S2 not written to the database"| R2
```

## `test_connection`

```mermaid
flowchart TD
    S(["POST /settings/test"]) --> A{"non-scripted provider without a key?"}
    A -- yes --> NK(["ok false, reason no_key"])
    A -- no --> B["provider_builder(settings).complete(ping)"]
    B --> C{"raised?"}
    C -- no --> OK(["key_state verified, ok true"])
    C -- yes --> D{"reason from status code or class name only"}
    D -- "401 or 403 or Authentication" --> I(["key_state invalid, reason invalid_key"])
    D -- "404 or NotFound" --> M(["reason model_not_found"])
    D -- "Connection, Timeout, OSError" --> U(["reason unreachable"])
    D -- other --> O(["reason unavailable"])

    OK -.->|"SETTINGS-003<br/>S1 A working key tests ok"| R3[["SETTINGS-003"]]
    I -.->|"SETTINGS-003<br/>S2 A rejected key is reported by reason and blocks runs"| R3
```

## `run_blocker` (called by `start_run`)

```mermaid
flowchart TD
    S(["start_run"]) --> A{"live_agent on?"}
    A -- no --> X(["403: replay only"])
    A -- yes --> B{"non-scripted provider and key_state invalid?"}
    B -- yes --> Y(["422: key rejected"])
    B -- no --> OK(["continue with the normal checks"])

    X -.->|"SETTINGS-004<br/>S2 live_agent off blocks runs"| R4[["SETTINGS-004"]]
    Y -.->|"SETTINGS-003<br/>S2, S3 A new key clears the invalid state"| R3[["SETTINGS-003"]]
```

## `guard_tools`

```mermaid
flowchart TD
    C(["tool call"]) --> A{"tool name in MUTATING_TOOLS?"}
    A -- no --> RUN(["run the tool"])
    A -- yes --> B{"autonomy is ask?"}
    B -- no --> RUN
    B -- yes --> D{"approval bound to this run, or a free approval binds now?"}
    D -- yes --> RUN
    D -- no --> E(["tool error approval_required, no change, no revision"])

    E -.->|"SETTINGS-005<br/>S1 Ask mode blocks a mutation and creates no revision"| R5[["SETTINGS-005"]]
    RUN -.->|"SETTINGS-005<br/>S2 An approval covers exactly one run, S3 reads and agentic are never blocked"| R5
```

## Budget and composition (`create_default_app`)

```mermaid
flowchart TD
    R(["run starts"]) --> A["make_runner budget callable reads max_iterations and max_tool_calls now"]
    A --> B["provider factory reads provider, model and the live key now"]
    B --> L(["run_agent"])
    Q(["POST /settings/budget/raise"]) --> C["double both limits, capped at 64 and 200; persist"]
    C --> D{"changed?"}
    D -- yes --> T(["raised true"])
    D -- no --> F(["raised false"])

    L -.->|"SETTINGS-006<br/>S1 A run uses the limit set before it started"| R6[["SETTINGS-006"]]
    T -.->|"SETTINGS-006<br/>S2 Raising doubles up to the ceiling"| R6
    F -.-> R6
```

## Known gaps

- The key is lost on restart by design (SETTINGS-002); there is no encrypted-at-rest option.
- The invalid state is set only by the connection test, not by a provider failure inside a run.
- `MUTATING_TOOLS` is an explicit list: a new mutating tool that is not added there is not covered by "Ask before changes".
