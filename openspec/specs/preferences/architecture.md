# preferences — Code Paths

Diagram of `src/domain/preferences.py`, `src/store/preferences.py`, `src/api/preferences_routes.py`,
`src/agent/preference_tools.py`, `src/agent/preference_brief.py`, `src/agent/preference_learning.py`,
`src/agent/preference_llm.py` and the preference parts of `src/agent/runner.py` and `src/app.py`,
annotated with the requirement IDs from `spec.md` that cover each path. One diagram per function/class.

## `initial_status` / `normalise` (`src/domain/preferences.py`)

```mermaid
flowchart TD
    A(["initial_status(source)"]) --> B{"source == user?"}
    B -- yes --> C["return confirmed"]
    B -- no --> D["return proposed"]
    C -.->|"PREFERENCES-001\nScenario: S2"| R1[["PREFERENCES-001"]]
    D -.->|"PREFERENCES-001\nScenario: S2"| R1
    N(["normalise(text)"]) --> M["casefold, collapse whitespace, return"]
    M -.->|"PREFERENCES-005\nScenario: S3"| R5[["PREFERENCES-005"]]
```

## `PreferenceStore` (`src/store/preferences.py`)

```mermaid
flowchart TD
    subgraph create["create(text, category, source, evidence)"]
        C1(["create"]) --> C2{"text, category, source valid?"}
        C2 -- no --> C3["raise ValidationError, nothing stored"]
        C2 -- yes --> C4["INSERT with status = initial_status(source)"]
        C4 --> C5["return get(PREF-seq)"]
    end
    subgraph get["get(pref_id)"]
        G1(["get"]) --> G2{"id parses and row exists, not deleted?"}
        G2 -- no --> G3["raise PreferenceNotFound"]
        G2 -- yes --> G4["return Preference"]
    end
    subgraph update["update / confirm / delete"]
        U1(["update, confirm, delete"]) --> U2["get(pref_id), unknown raises PreferenceNotFound"]
        U2 --> U3{"which operation?"}
        U3 -- update --> U4["set text/category, bump updated_at"]
        U3 -- confirm --> U5["status = confirmed, source unchanged, bump updated_at"]
        U3 -- delete --> U6["soft delete: set deleted_at, row and seq stay"]
    end
    subgraph lists["list / confirmed_recent / knows_text"]
        L1(["list(status, category)"]) --> L2["non-deleted rows, oldest first, filtered"]
        L3(["confirmed_recent"]) --> L4["confirmed rows sorted by updated_at, id descending"]
        L5(["knows_text(text)"]) --> L6{"any stored row, deleted included, with equal normalised text?"}
        L6 -- yes --> L7["True"]
        L6 -- no --> L8["False"]
    end
    C3 -.->|"PREFERENCES-001\nScenario: S2"| R1[["PREFERENCES-001"]]
    C4 -.->|"PREFERENCES-001\nScenario: S1, S3"| R1
    U6 -.->|"PREFERENCES-001\nScenario: S1"| R1
    G3 -.->|"PREFERENCES-002\nScenario: S5"| R2[["PREFERENCES-002"]]
    U4 -.->|"PREFERENCES-002\nScenario: S3"| R2
    U5 -.->|"PREFERENCES-002\nScenario: S4"| R2
    L2 -.->|"PREFERENCES-002\nScenario: S2"| R2
    L4 -.->|"PREFERENCES-004\nScenario: S3"| R4[["PREFERENCES-004"]]
    L7 -.->|"PREFERENCES-005\nScenario: S3"| R5[["PREFERENCES-005"]]
```

## `make_preferences_router` (`src/api/preferences_routes.py`)

```mermaid
flowchart TD
    A(["HTTP /api/preferences"]) --> B{"method and path?"}
    B -- "GET" --> C{"status filter valid?"}
    C -- no --> C1["422"]
    C -- yes --> C2["200 list, oldest first"]
    B -- "POST" --> D{"body valid: text non-blank, known category?"}
    D -- no --> D1["422, nothing stored"]
    D -- yes --> D2["201, source user, status confirmed"]
    B -- "PATCH, confirm, DELETE" --> E{"PreferenceNotFound?"}
    E -- yes --> E1["404"]
    E -- no --> F{"body valid?"}
    F -- no --> F1["422"]
    F -- yes --> F2["200 or 204"]
    C1 -.->|"PREFERENCES-002\nScenario: S6"| R2[["PREFERENCES-002"]]
    C2 -.->|"PREFERENCES-002\nScenario: S2"| R2
    D1 -.->|"PREFERENCES-002\nScenario: S6"| R2
    D2 -.->|"PREFERENCES-002\nScenario: S1"| R2
    E1 -.->|"PREFERENCES-002\nScenario: S5"| R2
    F1 -.->|"PREFERENCES-002\nScenario: S6"| R2
    F2 -.->|"PREFERENCES-002\nScenario: S3, S4, S5"| R2
```

## `preference_tools` / `get_preferences` (`src/agent/preference_tools.py`)

```mermaid
flowchart TD
    A(["preference_tools(store)"]) --> B["return one Tool: get_preferences"]
    B -.->|"PREFERENCES-003\nScenario: S3"| R3[["PREFERENCES-003"]]
    G(["get(args, ctx)"]) --> H["store.preferences.confirmed_recent(category)"]
    H --> I{"category given?"}
    I -- yes --> J["only that category"]
    I -- no --> K["all confirmed"]
    J --> L["return id, text, category, source; no revision"]
    K --> L
    H -.->|"PREFERENCES-003\nScenario: S1"| R3
    J -.->|"PREFERENCES-003\nScenario: S2"| R3
```

## `build_brief` (`src/agent/preference_brief.py`)

```mermaid
flowchart TD
    A(["build_brief(store)"]) --> B["confirmed_recent()"]
    B --> C{"any confirmed?"}
    C -- no --> D["return empty string"]
    C -- yes --> E["header + first 15 lines PREF-xxx [category] text"]
    E --> F{"more than 15?"}
    F -- yes --> G["append: N more not shown, call get_preferences"]
    F -- no --> H["return block"]
    G --> H
    D -.->|"PREFERENCES-004\nScenario: S2"| R4[["PREFERENCES-004"]]
    E -.->|"PREFERENCES-004\nScenario: S1"| R4
    G -.->|"PREFERENCES-004\nScenario: S3"| R4
```

## `learn_preferences` (`src/agent/preference_learning.py`)

```mermaid
flowchart TD
    A(["learn_preferences(store, extractor, project_id)"]) --> B["transcript = last 6 messages; user_ids = ids of user messages"]
    B --> C["extractor.extract(transcript, stored preferences)"]
    C --> D{"extractor raised?"}
    D -- yes --> E["log exception class name only, store nothing more"]
    D -- no --> F["for each candidate"]
    F --> G{"message_id is a user message of the transcript?"}
    G -- no --> F1["skip"]
    G -- yes --> H{"text blank?"}
    H -- yes --> F1
    H -- no --> I{"knows_text: stored or removed duplicate?"}
    I -- yes --> F1
    I -- no --> J{"explicit?"}
    J -- yes --> K["create source user, confirmed, with evidence"]
    J -- no --> L["create source inferred, proposed, with evidence"]
    E -.->|"PREFERENCES-005\nScenario: S5"| R5[["PREFERENCES-005"]]
    G -.->|"PREFERENCES-005\nScenario: S4"| R5
    I -.->|"PREFERENCES-005\nScenario: S3"| R5
    K -.->|"PREFERENCES-005\nScenario: S1"| R5
    L -.->|"PREFERENCES-005\nScenario: S2"| R5
```

## `LLMPreferenceExtractor` and `extraction_model` (`src/agent/preference_llm.py`)

```mermaid
flowchart TD
    subgraph extract["LLMPreferenceExtractor.extract"]
        A(["extract(transcript, existing)"]) --> B["prompt = stored list + conversation lines with message ids"]
        B --> C["provider.complete with propose_preferences tool, system = EXTRACTION_PROMPT"]
        C --> D{"tool call named propose_preferences?"}
        D -- no --> E["return empty list"]
        D -- yes --> F{"each item valid: text, known category, explicit, message_id?"}
        F -- no --> G["drop item, log info"]
        F -- yes --> H["Candidate"]
        H --> I["return candidates"]
    end
    subgraph model["extraction_model(provider, run_model, override)"]
        M1(["extraction_model"]) --> M2{"override set?"}
        M2 -- yes --> M3["return override"]
        M2 -- no --> M4{"provider == anthropic?"}
        M4 -- yes --> M5["return claude-haiku-5-5"]
        M4 -- no --> M6["return run_model"]
    end
    C -.->|"PREFERENCES-006\nScenario: S4"| R6[["PREFERENCES-006"]]
    M3 -.->|"PREFERENCES-006\nScenario: S3"| R6
    M5 -.->|"PREFERENCES-006\nScenario: S3"| R6
    M6 -.->|"PREFERENCES-006\nScenario: S3"| R6
    H -.->|"PREFERENCES-005"| R5[["PREFERENCES-005"]]
```

## `make_runner` preference hooks (`src/agent/runner.py`) and wiring (`src/app.py`)

```mermaid
flowchart TD
    A(["runner(ctx)"]) --> B["_with_brief(brief, ctx.user_message)"]
    B --> C{"brief block empty?"}
    C -- yes --> D["user_message unchanged"]
    C -- no --> E["block + blank line + user_message"]
    D --> F["run_agent(...)"]
    E --> F
    F --> G{"result.status == completed and learn set?"}
    G -- no --> H["return, no learning"]
    G -- yes --> I["asyncio.create_task(learn(project_id)), kept in _detached"]
    W(["create_default_app"]) --> X{"TIMBER_PREFERENCE_LEARNING?"}
    X -- "invalid" --> X1["raise ValueError without the value"]
    X -- off --> X2["no extractor, learn = None"]
    X -- on --> X3["LLMPreferenceExtractor; learn skips provider scripted"]
    D -.->|"PREFERENCES-004\nScenario: S2"| R4[["PREFERENCES-004"]]
    E -.->|"PREFERENCES-004\nScenario: S1"| R4
    H -.->|"PREFERENCES-005\nScenario: S6"| R5[["PREFERENCES-005"]]
    I -.->|"PREFERENCES-005\nScenario: S5, S1"| R5
    X1 -.->|"PREFERENCES-006\nScenario: S2"| R6[["PREFERENCES-006"]]
    X2 -.->|"PREFERENCES-006\nScenario: S1"| R6
```

## Known gaps

- `PreferenceStore` / `get` and `update`: an unparsable id (e.g. `PREF-x`) raises `PreferenceNotFound` the same way as an unknown one; no scenario names this case.
- `learn_preferences` / blank text (`H`): skipping a blank candidate is stated in PREFERENCES-005's text but has no scenario of its own; it is covered by a requirement-level test only.
- `LLMPreferenceExtractor.extract` / `E` (no `propose_preferences` call) and `G` (malformed item dropped): no scenario in `spec.md`; covered only by a requirement-level test for the malformed item, none for the missing call.
- `make_runner` / `_with_brief`: an exception raised by `brief()` (for example a database error) is not caught and fails the run before `run_agent` starts; no requirement says what should happen.
- `make_runner` / `G` (`learn` on `cancelled`, `budget_exceeded`, `failed`): covered for `failed` only; `cancelled` and `budget_exceeded` share the same branch but no scenario names them.
- `create_default_app` / `learn` skips the `scripted` provider: stated in PREFERENCES-005's text, no scenario.
