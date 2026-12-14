# agent-loop — Code Paths

Diagram of `src/agent/loop.py`, `src/agent/runner.py`, `src/agent/state.py`, `src/agent/builtin_tools.py`,
`src/agent/ports.py`, `src/agent/providers/scripted.py`, `src/agent/providers/anthropic.py` and `src/app.py`,
annotated with the requirement IDs from `spec.md` that cover each path. One diagram per function/class.

Not diagrammed (no branching logic): the dataclasses in `types.py`, `Tool`/`ToolContext` in `tools.py`, the
`ProjectState`/`ProjectHandle`/`LLMProvider` protocols, `ProviderUnavailable`, `PartNotFound`, the unused
`SYSTEM_PROMPT` constant in `prompts.py`, and the test doubles in `testing.py` (`InMemoryProjectState`, `EventRecorder`).

## `run_agent`

Main loop. Calls the inner `finish`, `execute` and `on_text` (diagrammed separately below).

```mermaid
flowchart TD
    S(["run_agent start"]) --> A["registry, tool specs, messages = user turn, usage = 0"]
    A --> L{"cancelled() ?"}
    L -- yes --> FC["return finish cancelled"]
    L -- no --> B{"iterations >= max_iterations ?"}
    B -- yes --> FB["return finish budget_exceeded"]
    B -- no --> C["iterations += 1, message_id = msg-n"]
    C --> D["turn = await provider.complete(messages, specs, on_text)"]
    D -- "provider raises Exception" --> EX["return finish failed with exception class name only"]
    D -- "asyncio.CancelledError" --> CE["finish cancelled, re-raise CancelledError"]
    D --> E["add turn usage to input and output tokens"]
    E --> F{"turn.text non-empty ?"}
    F -- yes --> G{"no chunks streamed ?"}
    G -- yes --> G1["on_text(turn.text) as one delta"]
    G -- no --> H
    G1 --> H["emit assistant.message with joined chunks, counters.msg += 1"]
    F -- no --> I["no assistant events"]
    H --> J["messages.append(assistant turn)"]
    I --> J
    J --> K{"turn.tool_calls empty ?"}
    K -- yes --> FD["return finish completed"]
    K -- no --> M["next tool call"]
    M --> N{"cancelled() ?"}
    N -- yes --> FC2["return finish cancelled"]
    N -- no --> O{"tool_calls >= max_tool_calls ?"}
    O -- yes --> FB2["return finish budget_exceeded"]
    O -- no --> P["results.append(await execute(call))"]
    P -- "more calls" --> M
    P -- "calls done" --> Q["messages.append(tool results as observations)"]
    Q --> L

    FD -.->|"AGENT-LOOP-001<br/>Scenario: Text-only run completes"| R001[["AGENT-LOOP-001"]]
    EX -.->|"AGENT-LOOP-001<br/>Scenario: Provider failure still yields one terminal event"| R001
    EX -.->|"AGENT-LOOP-010<br/>Scenario: Provider error message is not leaked"| R010[["AGENT-LOOP-010"]]
    H -.->|"AGENT-LOOP-005<br/>Scenario: Deltas concatenate to the final message"| R005[["AGENT-LOOP-005"]]
    Q -.->|"AGENT-LOOP-002<br/>Scenario: Observation reaches the next provider turn"| R002[["AGENT-LOOP-002"]]
    FB -.->|"AGENT-LOOP-006<br/>Scenario: Iteration limit"| R006[["AGENT-LOOP-006"]]
    FB2 -.->|"AGENT-LOOP-006<br/>Scenario: Tool-call limit"| R006
    FC2 -.->|"AGENT-LOOP-007<br/>Scenario: Cancel between tool calls"| R007[["AGENT-LOOP-007"]]
    CE -.->|"AGENT-LOOP-007<br/>Scenario: Task cancelled mid-tool (outer handler)"| R007
```

## `run_agent.on_text`

Inner callback handed to the provider; one per iteration.

```mermaid
flowchart TD
    S(["on_text(chunk)"]) --> A["chunks.append(chunk)"]
    A --> B["emit assistant.delta with message_id and chunk"]
    B --> E(["return"])

    B -.->|"AGENT-LOOP-005<br/>Scenario: Deltas concatenate to the final message"| R005[["AGENT-LOOP-005"]]
```

## `run_agent.finish`

Single-shot terminal event.

```mermaid
flowchart TD
    S(["finish(status, error)"]) --> A{"result already set ?"}
    A -- yes --> B["return existing result, emit nothing"]
    A -- no --> C["emit run.finished with status, error and usage snapshot"]
    C --> D["result = RunResult(status, error), return it"]

    B -.->|"AGENT-LOOP-001<br/>Scenario: Provider failure still yields one terminal event"| R001[["AGENT-LOOP-001"]]
    C -.->|"AGENT-LOOP-001<br/>Scenario: Text-only run completes"| R001
```

## `run_agent.execute`

Runs one tool call as a `step.started` / `step.finished` pair.

```mermaid
flowchart TD
    S(["execute(call)"]) --> A["step_id = step-n, tool_calls += 1"]
    A --> B["emit step.started kind tool, phase null"]
    B --> C{"tool registered ?"}
    C -- no --> X["raise LookupError unknown tool"]
    C -- yes --> D{"input passes model_validate ?"}
    D -- no --> V["pydantic ValidationError"]
    D -- yes --> E{"tool.run raises ?"}
    E -- yes --> T["tool exception"]
    E -- no --> F{"result is awaitable ?"}
    F -- yes --> G["output = await output"]
    F -- no --> H
    G -- "CancelledError" --> CX["close error with cancelled, re-raise"]
    G --> H["close ok with output and duration_ms"]
    X --> ERR["except Exception, message = str(exc) or class name"]
    V --> ERR
    T --> ERR
    ERR --> ERR2["close error with message, return ToolResult is_error"]
    H --> I{"ctx.revision set by the tool ?"}
    I -- yes --> J["emit revision.created with step_id and parts_changed"]
    I -- no --> K["no revision event"]
    J --> L["return ToolResult(call.id, output)"]
    K --> L

    H -.->|"AGENT-LOOP-002<br/>Scenario: Successful tool call is bracketed by started and finished"| R002[["AGENT-LOOP-002"]]
    L -.->|"AGENT-LOOP-002<br/>Scenario: Observation reaches the next provider turn"| R002
    X -.->|"AGENT-LOOP-003<br/>Scenario: Unknown tool"| R003[["AGENT-LOOP-003"]]
    V -.->|"AGENT-LOOP-003<br/>Scenario: Invalid input"| R003
    T -.->|"AGENT-LOOP-003<br/>Scenario: Tool raises"| R003
    CX -.->|"AGENT-LOOP-007<br/>Scenario: Task cancelled mid-tool"| R007[["AGENT-LOOP-007"]]
    J -.->|"AGENT-LOOP-004<br/>Scenario: add_part creates a revision"| R004[["AGENT-LOOP-004"]]
```

## `make_runner` / `runner`

Adapter from the backend `RunContext` to `run_agent`.

```mermaid
flowchart TD
    S(["runner(ctx)"]) --> A["provider = provider_factory()"]
    A -- "ProviderUnavailable" --> B["ctx.emit run.finished failed, error ProviderUnavailable, usage zeros"]
    B --> E1(["return normally"])
    A -- "any other exception" --> P["propagates to the backend supervisor"]
    A --> C["HandleProjectState(ctx.project)"]
    C --> D["budget = budget or Budget()"]
    D --> F["await run_agent with ctx.emit and ctx.cancelled"]
    F --> E2(["return"])

    B -.->|"AGENT-LOOP-012<br/>Scenario: Unavailable provider fails the run, not the runner"| R012[["AGENT-LOOP-012"]]
    B -.->|"AGENT-LOOP-011<br/>Scenario: Anthropic provider without a key fails cleanly"| R011[["AGENT-LOOP-011"]]
    F -.->|"AGENT-LOOP-012<br/>Scenario: make_runner drives run_agent through the context"| R012
```

## `create_default_app`

Default composition from environment variables, including the inner provider `factory`.

```mermaid
flowchart TD
    S(["create_default_app()"]) --> A["provider = env TIMBER_PROVIDER, default scripted"]
    A --> B{"provider is scripted or anthropic ?"}
    B -- no --> X["raise ValueError at startup"]
    B -- yes --> C["api_key = env ANTHROPIC_API_KEY or None"]
    C --> D["model = env TIMBER_MODEL or default"]
    D --> E["db_path = env TIMBER_DB, create parent directory"]
    E --> F{"provider is anthropic ?"}
    F -- yes --> G["factory builds AnthropicProvider(api_key, model) at run time"]
    F -- no --> H["factory = ScriptedProvider.plant_stand"]
    G --> I["create_app with Settings and runner = make_runner(factory, default_tools())"]
    H --> I
    I --> J(["return app, no provider constructed at startup"])

    H -.->|"AGENT-LOOP-011<br/>Scenario: Scripted default app runs end to end over HTTP"| R011[["AGENT-LOOP-011"]]
    G -.->|"AGENT-LOOP-011<br/>Scenario: Anthropic provider without a key fails cleanly"| R011
    J -.->|"AGENT-LOOP-011<br/>Scenario: Anthropic provider without a key fails cleanly (app still starts)"| R011
```

## `HandleProjectState`

Class: `ProjectState` port over the backend's per-run `ProjectHandle`.

```mermaid
flowchart TD
    subgraph CP["current_parts"]
        CP1(["current_parts()"]) --> CP2{"handle.current_revision() is None ?"}
        CP2 -- yes --> CP3["return empty list"]
        CP2 -- no --> CP4["return copy of revision.parts"]
    end
    subgraph AP["add_part"]
        AP1(["add_part(spec, run_id, summary)"]) --> AP2["parts = current_parts()"]
        AP2 --> AP3["id = handle.allocate_part_id(), build Part kind box"]
        AP3 --> AP4["handle.commit_revision(summary, parts plus new part)"]
        AP4 --> AP5(["return part and revision"])
    end
    subgraph RP["remove_part"]
        RP1(["remove_part(part_id, run_id, summary)"]) --> RP2{"part_id in current parts ?"}
        RP2 -- no --> RP3["raise PartNotFound, commit nothing"]
        RP2 -- yes --> RP4["handle.commit_revision(summary, parts without it)"]
        RP4 --> RP5(["return revision"])
    end

    AP4 -.->|"AGENT-LOOP-012<br/>Scenario: add_part commits one revision through the handle"| R012[["AGENT-LOOP-012"]]
    RP3 -.->|"AGENT-LOOP-012<br/>Scenario: remove_part of an unknown id commits nothing"| R012
    RP3 -.->|"AGENT-LOOP-004<br/>Scenario: remove_part of an unknown id"| R004[["AGENT-LOOP-004"]]
```

## `NewPart._positive`

Validator on the `add_part` tool input model.

```mermaid
flowchart TD
    S(["_positive(size_mm)"]) --> A{"any dimension <= 0 ?"}
    A -- yes --> B["raise ValueError size_mm must be positive"]
    A -- no --> C["return size_mm"]

    B -.->|"AGENT-LOOP-003<br/>Scenario: Invalid input"| R003[["AGENT-LOOP-003"]]
```

## `_add_part`

```mermaid
flowchart TD
    S(["_add_part(args, ctx)"]) --> A["ctx.project.add_part(args, run_id, summary Add name)"]
    A --> B["ctx.revision = revision, ctx.parts_changed = new part id"]
    B --> C["return part_id and revision number"]

    C -.->|"AGENT-LOOP-004<br/>Scenario: add_part creates a revision"| R004[["AGENT-LOOP-004"]]
    A -.->|"AGENT-LOOP-004<br/>Scenario: Tools depend only on the port"| R004
```

## `_remove_part`

```mermaid
flowchart TD
    S(["_remove_part(args, ctx)"]) --> A["ctx.project.remove_part(part_id, run_id, summary Remove id)"]
    A -- "PartNotFound" --> X["propagates, ctx.revision stays None, becomes a tool error"]
    A --> B["ctx.revision = revision, ctx.parts_changed = part id"]
    B --> C["return removed id and revision number"]

    X -.->|"AGENT-LOOP-004<br/>Scenario: remove_part of an unknown id"| R004[["AGENT-LOOP-004"]]
    A -.->|"AGENT-LOOP-004<br/>Scenario: Tools depend only on the port"| R004
```

## `_get_project_summary`

```mermaid
flowchart TD
    S(["_get_project_summary(args, ctx)"]) --> A["parts = ctx.project.current_parts()"]
    A --> B["return id, name, size_mm per part, no revision set"]

    B -.->|"AGENT-LOOP-004<br/>Scenario: get_project_summary is read-only"| R004[["AGENT-LOOP-004"]]
    A -.->|"AGENT-LOOP-004<br/>Scenario: Tools depend only on the port"| R004
```

## `ScriptedProvider`

Class: deterministic provider; `complete` and the `plant_stand` constructor.

```mermaid
flowchart TD
    subgraph CM["complete"]
        C1(["complete(messages, tool_specs, on_text)"]) --> C2{"turns left ?"}
        C2 -- no --> C3["turn = AssistantTurn text Done."]
        C2 -- yes --> C4["turn = pop first scripted turn"]
        C4 --> C5{"turn is callable ?"}
        C5 -- yes --> C6["turn = turn(messages)"]
        C5 -- no --> C7
        C6 --> C7{"on_text given ?"}
        C3 --> C7
        C7 -- yes --> C8["call on_text for each word chunk"]
        C7 -- no --> C9
        C8 --> C9["rewrite each tool call id to call_n"]
        C9 --> C10(["return AssistantTurn with fixed usage 10 in, 5 out"])
    end
    subgraph PS["plant_stand"]
        P1(["plant_stand()"]) --> P2["turns: base, two uprights, three shelves"]
        P2 --> P3["final callable counts tool results for the summary text"]
        P3 --> P4(["return ScriptedProvider(turns)"])
    end

    C9 -.->|"AGENT-LOOP-008<br/>Scenario: Deterministic replay"| R008[["AGENT-LOOP-008"]]
    P4 -.->|"AGENT-LOOP-008<br/>Scenario: Plant-stand scenario"| R008
```

## `AnthropicProvider`

Class: Anthropic Messages API adapter (`__init__` and `complete`); message mapping is in `_to_api_message` below.

```mermaid
flowchart TD
    subgraph IN["__init__"]
        I1(["AnthropicProvider(api_key, model, client, ...)"]) --> I2{"client injected ?"}
        I2 -- yes --> I8["self._client = client"]
        I2 -- no --> I3{"api_key or env ANTHROPIC_API_KEY ?"}
        I3 -- no --> I4["raise ProviderUnavailable, message without key material"]
        I3 -- yes --> I5{"anthropic package importable ?"}
        I5 -- no --> I6["raise ProviderUnavailable package not installed"]
        I5 -- yes --> I7["client = anthropic.AsyncAnthropic(api_key)"]
        I7 --> I8
    end
    subgraph CM["complete"]
        C1(["complete(messages, tool_specs, on_text)"]) --> C2["request = model, max_tokens, mapped messages, tool specs"]
        C2 --> C3{"system prompt set ?"}
        C3 -- yes --> C4["request.system = system"]
        C3 -- no --> C5
        C4 --> C5["response = await client.messages.create(request)"]
        C5 -- "API error" --> C6["propagates, run_agent reports class name"]
        C5 --> C7["text = joined text blocks, calls = tool_use blocks"]
        C7 --> C8{"text and on_text ?"}
        C8 -- yes --> C9["on_text(text) once, no streaming"]
        C8 -- no --> C10
        C9 --> C10["usage = input and output tokens"]
        C10 --> C11(["return AssistantTurn(text, calls, usage)"])
    end

    I4 -.->|"AGENT-LOOP-009<br/>Scenario: Missing key or package fails early"| R009[["AGENT-LOOP-009"]]
    C11 -.->|"AGENT-LOOP-009<br/>Scenario: Response mapping with a stub client"| R009
    C6 -.->|"AGENT-LOOP-010<br/>Scenario: Provider error message is not leaked"| R010[["AGENT-LOOP-010"]]
```

## `_to_api_message`

Maps a neutral `ChatMessage` to the Anthropic message format.

```mermaid
flowchart TD
    S(["_to_api_message(message)"]) --> A{"message.role"}
    A -- user --> B["return user message with plain text"]
    A -- tool --> C["one tool_result block per result: tool_use_id, JSON content, is_error"]
    C --> D["return user message with tool_result blocks"]
    A -- assistant --> E{"message.text non-empty ?"}
    E -- yes --> F["blocks = text block"]
    E -- no --> G["blocks = empty"]
    F --> H["append one tool_use block per tool call"]
    G --> H
    H --> I["return assistant message with blocks"]

    D -.->|"AGENT-LOOP-009<br/>Scenario: Response mapping with a stub client"| R009[["AGENT-LOOP-009"]]
    I -.->|"AGENT-LOOP-009<br/>Scenario: Response mapping with a stub client"| R009
```

## Known gaps

- `run_agent` / top-of-loop `cancelled()` check before a provider call (`FC`) has no scenario: AGENT-LOOP-007.S1 covers only cancellation between tool calls.
- `run_agent` / `CancelledError` raised while awaiting `provider.complete` (`CE`) has no scenario: AGENT-LOOP-007.S2 covers only a task cancelled mid-tool.
- `run_agent` / non-streaming provider branch (`G1`, `on_text(turn.text)` as one delta) and the empty-text turn (`I`, no assistant events) have no scenario; AGENT-LOOP-005 states the rule but only S1 (multi-chunk) is covered.
- `run_agent.execute` / awaitable tool result (`G`, async tools) is not mentioned in `spec.md`; it is only exercised incidentally by the AGENT-LOOP-007.S2 test.
- `run_agent.execute` / empty exception message falls back to the class name (`ERR`); not specified.
- `runner` / any exception other than `ProviderUnavailable` from `provider_factory` propagates to the backend (`P`); the agent-loop spec does not say so (backend-api handles it).
- `runner` / `budget or Budget()` default (`D`) has no scenario.
- `create_default_app` / invalid `TIMBER_PROVIDER` raising `ValueError` (`X`) is tested with a requirement-level marker only, and `TIMBER_MODEL` / `TIMBER_DB` defaults have no scenario.
- `AnthropicProvider.__init__` / `anthropic` package missing (`I6`) and injected-client (`I2`) branches have no scenario; AGENT-LOOP-009.S2 covers only the missing key.
- `AnthropicProvider.complete` / `system` prompt branch (`C4`) and the single-delta `on_text` branch (`C9`) have no scenario; the non-streaming `shortcut:` is not in `spec.md`.
- `_to_api_message` / the `user` role and the assistant message with empty text (`G`) have no scenario of their own (only the tool-result path is asserted by AGENT-LOOP-009.S1).
- `ScriptedProvider.complete` / exhausted-script fallback `Done.` (`C3`) and the callable-turn branch (`C6`) have no scenario.
