# agent-loop — Code Paths

Diagram of `src/agent/loop.py`, `src/agent/runner.py`, `src/agent/state.py`, `src/agent/builtin_tools.py`,
`src/agent/ports.py`, `src/agent/providers/scripted.py`, `src/agent/providers/anthropic.py`,
`src/agent/providers/openai.py` and `src/app.py`,
annotated with the requirement IDs from `spec.md` that cover each path (and, for the completion gate and the demo
wiring, the `VERIFY-010` / `VERIFY-011` IDs from `openspec/specs/verification/spec.md`). One diagram per function/class.
The `verify_design` tool and the gate class itself are in `openspec/specs/verification/architecture.md`.

Not diagrammed (no branching logic): the dataclasses in `types.py`, `Tool`/`ToolContext` in `tools.py`, the
`ProjectState`/`ProjectHandle`/`LLMProvider`/`CompletionGate` protocols and the `GateOutcome` dataclass, `ProviderUnavailable`, `PartNotFound`, the unused
`SYSTEM_PROMPT` constant in `prompts.py`, and the test doubles in `testing.py` (`InMemoryProjectState`, `EventRecorder`).

## `run_agent`

Main loop. Calls the inner `finish`, `open_step`, `phase_of`, `execute`, `run_gate` and `on_text` (diagrammed separately below).

```mermaid
flowchart TD
    S(["run_agent start"]) --> A["registry, tool specs, messages = user turn, usage = 0, counters msg step revisions repairs decision"]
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
    K -- yes --> K2{"gate is None or no revision created in this run ?"}
    K2 -- yes --> FD["return finish completed"]
    K2 -- no --> K3{"cancelled() ?"}
    K3 -- yes --> FC3["return finish cancelled, gate not called"]
    K3 -- no --> K4["outcome = await run_gate(gate), a check step"]
    K4 --> K5{"outcome verdict REPAIR and repairs < gate.max_repair_rounds ?"}
    K5 -- yes --> K6["repairs += 1, messages.append(user turn with outcome.feedback)"]
    K6 --> L
    K5 -- no --> FD2["return finish completed, a failing report stays in the log"]
    K -- no --> DEC{"turn.text non-empty ?"}
    DEC -- yes --> DEC1["decision_id = dec-n, emit decision.recorded with the turn text, before any step"]
    DEC -- no --> DEC2["decision_id = None"]
    DEC1 --> M["next tool call"]
    DEC2 --> M
    M --> N{"cancelled() ?"}
    N -- yes --> FC2["return finish cancelled"]
    N -- no --> O{"tool_calls >= max_tool_calls ?"}
    O -- yes --> FB2["return finish budget_exceeded"]
    O -- no --> P["results.append(await execute(call, decision_id))"]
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
    FC -.->|"AGENT-LOOP-030<br/>Scenario: Already cancelled before the first provider call"| R030[["AGENT-LOOP-030"]]
    CE -.->|"AGENT-LOOP-030<br/>Scenario: Task cancelled while awaiting the provider"| R030
    G1 -.->|"AGENT-LOOP-031<br/>Scenario: Text without streaming becomes one delta"| R031[["AGENT-LOOP-031"]]
    I -.->|"AGENT-LOOP-031<br/>Scenario: Empty text emits nothing and keeps message ids dense"| R031
    K2 -.->|"VERIFY-010<br/>Scenario: Without a gate nothing changes"| V010[["VERIFY-010"]]
    K2 -.->|"VERIFY-010<br/>Scenario: A chat-only run is not gated"| V010
    FD2 -.->|"VERIFY-010<br/>Scenario: A passing design completes after one check step"| V010
    K6 -.->|"VERIFY-010<br/>Scenario: A REPAIR verdict feeds the report back and the agent fixes the design"| V010
    FD2 -.->|"VERIFY-010<br/>Scenario: Repair rounds are bounded"| V010
    FB -.->|"VERIFY-010<br/>Scenario: The normal budget still bounds repair"| V010
    FC3 -.->|"VERIFY-010<br/>Scenario: Cancellation wins over the gate"| V010
    DEC1 -.->|"AGENT-LOOP-101<br/>Scenario: Decision precedes its steps"| R101[["AGENT-LOOP-101"]]
    DEC2 -.->|"AGENT-LOOP-101<br/>Scenario: No text, no decision"| R101
    K6 -.->|"AGENT-LOOP-100<br/>Scenario: Phases in a repair round (repairs counter drives phase_of)"| R100[["AGENT-LOOP-100"]]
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

## `run_agent.open_step`

Opens a `step.started` event and returns the closer that emits the paired `step.finished`; shared by `execute` and `run_gate`.

```mermaid
flowchart TD
    S(["open_step(kind, name, input, phase, decision_id)"]) --> A["counters.step += 1, step_id = step-n"]
    A --> B["emit step.started with kind, name, phase, input, decision_id"]
    B --> C["return close(status, output, error, revision_id)"]
    C --> D(["close: emit step.finished with step_id, status, output, duration_ms, error, revision_id"])

    B -.->|"AGENT-LOOP-002<br/>Scenario: Successful tool call is bracketed by started and finished"| R002[["AGENT-LOOP-002"]]
    D -.->|"AGENT-LOOP-002<br/>Scenario: Successful tool call is bracketed by started and finished"| R002
    A -.->|"VERIFY-010<br/>Scenario: A REPAIR verdict feeds the report back and the agent fixes the design (consecutive step ids)"| V010[["VERIFY-010"]]
    B -.->|"AGENT-LOOP-100<br/>Scenario: Phases before a repair round"| R100[["AGENT-LOOP-100"]]
    B -.->|"AGENT-LOOP-101<br/>Scenario: Decision precedes its steps"| R101[["AGENT-LOOP-101"]]
    D -.->|"AGENT-LOOP-102<br/>Scenario: Mutating step links its revision"| R102[["AGENT-LOOP-102"]]
```

## `run_agent.phase_of`

Pure function of loop state (the `repairs` counter), never of model output: maps a tool's `Tool.phase` hint, or the gate, to one of the step phases.

```mermaid
flowchart TD
    S(["phase_of(hint, gate_step)"]) --> A{"repairs > 0 ?"}
    A -- yes --> B{"gate_step or hint == verify ?"}
    B -- yes --> V2["return verify_again"]
    B -- no --> C{"hint == understand ?"}
    C -- yes --> DG["return diagnose"]
    C -- no --> RD["return redesign"]
    A -- no --> D{"gate_step ?"}
    D -- yes --> VF["return verify"]
    D -- no --> E{"hint set ?"}
    E -- yes --> H["return the hint (understand or verify)"]
    E -- no --> DS["return design"]

    H -.->|"AGENT-LOOP-100<br/>Scenario: Phases before a repair round"| R100[["AGENT-LOOP-100"]]
    DS -.->|"AGENT-LOOP-100<br/>Scenario: Phases before a repair round"| R100
    VF -.->|"AGENT-LOOP-100<br/>Scenario: Phases before a repair round"| R100
    V2 -.->|"AGENT-LOOP-100<br/>Scenario: Phases in a repair round"| R100
    DG -.->|"AGENT-LOOP-100<br/>Scenario: Phases in a repair round"| R100
    RD -.->|"AGENT-LOOP-100<br/>Scenario: Phases in a repair round"| R100
```

## `run_agent.execute`

Runs one tool call as a `step.started` / `step.finished` pair.

```mermaid
flowchart TD
    S(["execute(call, decision_id)"]) --> A["tool_calls += 1, tool = registry.get(name)"]
    A --> B["open_step kind tool, phase_of(tool.phase), decision_id"]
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
    G --> H["close ok with output, duration_ms and revision_id = ctx.revision.id or None"]
    X --> ERR["except Exception, message = str(exc) or class name"]
    V --> ERR
    T --> ERR
    ERR --> ERR2["close error with message, revision_id None, return ToolResult is_error"]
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
    G -.->|"AGENT-LOOP-032<br/>Scenario: Async tool is awaited"| R032[["AGENT-LOOP-032"]]
    ERR -.->|"AGENT-LOOP-032<br/>Scenario: Empty exception message falls back to the class name"| R032
    B -.->|"AGENT-LOOP-100<br/>Scenario: Phases before a repair round"| R100[["AGENT-LOOP-100"]]
    B -.->|"AGENT-LOOP-101<br/>Scenario: Decision precedes its steps"| R101[["AGENT-LOOP-101"]]
    H -.->|"AGENT-LOOP-102<br/>Scenario: Mutating step links its revision"| R102[["AGENT-LOOP-102"]]
    ERR2 -.->|"AGENT-LOOP-102<br/>Scenario: Gate step links the checked revision, read-only step none (failed step has no revision)"| R102
```

## `run_agent.run_gate`

One completion-gate check as a `kind="check"` step; check steps do not count toward `max_tool_calls`.

```mermaid
flowchart TD
    S(["run_gate(gate)"]) --> A["close = open_step check, verify_design, empty input, phase_of(gate_step) = verify or verify_again, no decision"]
    A --> B["outcome = await gate.check(project)"]
    B -- "asyncio.CancelledError" --> CX["close error with cancelled, re-raise CancelledError"]
    B -- "any other Exception" --> ER["close error with the exception class name, return None"]
    B --> OK["close ok with output = outcome.report and revision_id = project.current_revision().id, return outcome"]

    OK -.->|"VERIFY-010<br/>Scenario: A passing design completes after one check step"| V010[["VERIFY-010"]]
    ER -.->|"VERIFY-010<br/>Scenario: A crashing gate does not crash the run"| V010
    A -.->|"AGENT-LOOP-100<br/>Scenario: Phases in a repair round"| R100[["AGENT-LOOP-100"]]
    A -.->|"AGENT-LOOP-101<br/>Scenario: No text, no decision (gate step has no decision)"| R101[["AGENT-LOOP-101"]]
    OK -.->|"AGENT-LOOP-102<br/>Scenario: Gate step links the checked revision, read-only step none"| R102[["AGENT-LOOP-102"]]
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
    D --> F["await run_agent with ctx.emit, ctx.cancelled and gate = the gate given to make_runner (or None)"]
    F --> E2(["return"])

    B -.->|"AGENT-LOOP-012<br/>Scenario: Unavailable provider fails the run, not the runner"| R012[["AGENT-LOOP-012"]]
    B -.->|"AGENT-LOOP-011<br/>Scenario: Anthropic provider without a key fails cleanly"| R011[["AGENT-LOOP-011"]]
    F -.->|"AGENT-LOOP-012<br/>Scenario: make_runner drives run_agent through the context"| R012
    D -.->|"AGENT-LOOP-036<br/>Scenario: Default budget applies"| R036[["AGENT-LOOP-036"]]
    P -.->|"AGENT-LOOP-036<br/>Scenario: Other factory errors propagate"| R036
    F -.->|"VERIFY-011<br/>Scenario: The scripted demo repairs itself and ends verified (gate reaches run_agent)"| V011[["VERIFY-011"]]
```

## `create_default_app`

Default composition from environment variables, including the inner provider `factory`, the kernel, the gate and the warm-up thread.

```mermaid
flowchart TD
    S(["create_default_app()"]) --> A["provider = env TIMBER_PROVIDER, default scripted"]
    A --> B{"provider is scripted, anthropic or openai ?"}
    B -- no --> X["raise ValueError naming TIMBER_PROVIDER at startup"]
    B -- yes --> C["key var and default model by provider: ANTHROPIC_API_KEY or OPENAI_API_KEY"]
    C --> D["api_key = env key var or None, model = env TIMBER_MODEL or default"]
    D --> E["db_path = env TIMBER_DB, create parent directory"]
    E --> F{"provider is anthropic or openai ?"}
    F -- yes --> G["factory builds AnthropicProvider or OpenAIProvider(api_key, model) at run time"]
    F -- no --> H["factory = ScriptedProvider.plant_stand"]
    G --> K0["kernel = CadQueryKernel(), config = VerifyConfig()"]
    H --> K0
    K0 --> K1{"env TIMBER_VERIFY == off ?"}
    K1 -- yes --> K2["gate = None, verify_design stays registered"]
    K1 -- no --> K3["gate = VerificationGate(kernel, config)"]
    K2 --> W{"env TIMBER_WARMUP == off ?"}
    K3 --> W
    W -- no --> W1["start a daemon thread running _warm_up(kernel)"]
    W -- yes --> I
    W1 --> I["create_app(Settings, kernel, runner = make_runner(factory, default_tools + verify_design_tool, gate))"]
    I --> J(["return app, no provider constructed at startup"])

    H -.->|"AGENT-LOOP-011<br/>Scenario: Scripted default app runs end to end over HTTP"| R011[["AGENT-LOOP-011"]]
    G -.->|"AGENT-LOOP-011<br/>Scenario: Anthropic provider without a key fails cleanly"| R011
    J -.->|"AGENT-LOOP-011<br/>Scenario: Anthropic provider without a key fails cleanly (app still starts)"| R011
    X -.->|"AGENT-LOOP-021<br/>Scenario: Unknown provider still fails at startup"| R021[["AGENT-LOOP-021"]]
    G -.->|"AGENT-LOOP-021<br/>Scenario: OpenAI without a key fails the run cleanly"| R021
    D -.->|"AGENT-LOOP-021<br/>Scenario: Key present is reported"| R021
    K2 -.->|"VERIFY-011<br/>Scenario: The gate can be switched off"| V011[["VERIFY-011"]]
    K3 -.->|"VERIFY-011<br/>Scenario: The scripted demo repairs itself and ends verified"| V011
    J -.->|"VERIFY-011<br/>Scenario: A broken kernel degrades to INCONCLUSIVE, not a crash"| V011
```

## `_warm_up`

Daemon-thread body that triggers the first (slow) `cadquery` import.

```mermaid
flowchart TD
    S(["_warm_up(kernel)"]) --> A["kernel.build of an empty list"]
    A -- "any Exception" --> B["suppressed: a missing kernel later shows up as INCONCLUSIVE"]
    A --> C(["return"])
    B --> C

    B -.->|"VERIFY-011<br/>Scenario: A broken kernel degrades to INCONCLUSIVE, not a crash"| V011[["VERIFY-011"]]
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
        P1(["plant_stand()"]) --> P2["turns: base, two uprights, three 300 mm shelves"]
        P2 --> P3["fourth turn is a callable that counts tool results for the summary text"]
        P3 --> P5["two repair turns, reached only after gate feedback: remove P-004 to P-006 and add three 220 mm shelves, then summarise six parts"]
        P5 --> P4(["return ScriptedProvider(turns)"])
    end

    C9 -.->|"AGENT-LOOP-008<br/>Scenario: Deterministic replay"| R008[["AGENT-LOOP-008"]]
    P4 -.->|"AGENT-LOOP-008<br/>Scenario: Plant-stand scenario"| R008
    C3 -.->|"AGENT-LOOP-035<br/>Scenario: Exhausted script"| R035[["AGENT-LOOP-035"]]
    C6 -.->|"AGENT-LOOP-035<br/>Scenario: Callable turn sees the history"| R035
    P3 -.->|"VERIFY-011<br/>Scenario: The demo without a gate is unchanged"| V011[["VERIFY-011"]]
    P5 -.->|"VERIFY-011<br/>Scenario: The scripted demo repairs itself and ends verified"| V011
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
    I8 -.->|"AGENT-LOOP-033<br/>Scenario: Injected client needs no key"| R033[["AGENT-LOOP-033"]]
    I6 -.->|"AGENT-LOOP-033<br/>Scenario: Missing package fails with ProviderUnavailable"| R033
    C4 -.->|"AGENT-LOOP-034<br/>Scenario: System prompt is optional"| R034[["AGENT-LOOP-034"]]
    C9 -.->|"AGENT-LOOP-034<br/>Scenario: One delta per turn"| R034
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
    B -.->|"AGENT-LOOP-034<br/>Scenario: User and empty-text assistant messages"| R034[["AGENT-LOOP-034"]]
    G -.->|"AGENT-LOOP-034<br/>Scenario: User and empty-text assistant messages"| R034
```

## `OpenAIProvider`

Class: OpenAI Chat Completions adapter (`__init__` and `complete`); argument parsing and message mapping are below.

```mermaid
flowchart TD
    subgraph IN["__init__"]
        I1(["OpenAIProvider(api_key, model, client)"]) --> I2{"client injected ?"}
        I2 -- yes --> I8["self._client = client"]
        I2 -- no --> I3{"api_key or env OPENAI_API_KEY ?"}
        I3 -- no --> I4["raise ProviderUnavailable, message without key material"]
        I3 -- yes --> I5{"openai package importable ?"}
        I5 -- no --> I6["raise ProviderUnavailable package not installed"]
        I5 -- yes --> I7["client = openai.AsyncOpenAI(api_key)"]
        I7 --> I8
    end
    subgraph CM["complete"]
        C1(["complete(messages, tool_specs, on_text)"]) --> C2["request = model, mapped chat messages"]
        C2 --> C3{"tool_specs non-empty ?"}
        C3 -- yes --> C4["request.tools = one function tool per spec"]
        C3 -- no --> C5
        C4 --> C5["response = await client.chat.completions.create(request)"]
        C5 -- "API error" --> C6["propagates, run_agent reports class name"]
        C5 --> C7["text = first choice content or empty, calls = tool_calls with parsed arguments"]
        C7 --> C8{"text and on_text ?"}
        C8 -- yes --> C9["on_text(text) once, no streaming"]
        C8 -- no --> C10
        C9 --> C10["usage = prompt and completion tokens"]
        C10 --> C11(["return AssistantTurn(text, calls, usage)"])
    end

    I4 -.->|"AGENT-LOOP-020<br/>Scenario: Missing key fails early"| R020[["AGENT-LOOP-020"]]
    C11 -.->|"AGENT-LOOP-020<br/>Scenario: Response mapping with a stub client"| R020
    C6 -.->|"AGENT-LOOP-010<br/>Scenario: Provider error message is not leaked"| R010[["AGENT-LOOP-010"]]
```

## `_parse_arguments`

Parses the JSON-string function arguments of an OpenAI tool call.

```mermaid
flowchart TD
    S(["_parse_arguments(raw)"]) --> A{"json.loads succeeds ?"}
    A -- no --> B["return empty dict"]
    A -- yes --> C{"value is a dict ?"}
    C -- yes --> D["return value"]
    C -- no --> E["return empty dict"]

    B -.->|"AGENT-LOOP-020<br/>Scenario: Invalid function arguments become an empty input"| R020[["AGENT-LOOP-020"]]
```

## `_to_api_messages` (OpenAI)

Maps a neutral `ChatMessage` to a list of OpenAI chat messages (a tool message becomes one `tool` message per result).

```mermaid
flowchart TD
    S(["_to_api_messages(message)"]) --> A{"message.role"}
    A -- user --> B["return one user message with plain text"]
    A -- tool --> C["one tool message per result: tool_call_id and JSON content"]
    A -- assistant --> D["assistant message, content = text or null"]
    D --> E{"tool_calls present ?"}
    E -- yes --> F["tool_calls with id, name and JSON-string arguments"]
    E -- no --> G["return assistant message"]
    F --> G

    C -.->|"AGENT-LOOP-020<br/>Scenario: Response mapping with a stub client"| R020[["AGENT-LOOP-020"]]
    F -.->|"AGENT-LOOP-020<br/>Scenario: Response mapping with a stub client"| R020
```

## Known gaps

- `OpenAIProvider.__init__` / `openai` package missing (`I6`) and injected-client (`I2`) branches have no scenario; AGENT-LOOP-020.S3 covers only the missing key.
- `OpenAIProvider.complete` / the no-tools branch (`C3`, no `tools` key when `tool_specs` is empty) and the empty `content` of an assistant message (`D`) have no scenario.
- `_parse_arguments` / valid JSON that is not an object (`E`) has no scenario; AGENT-LOOP-020.S2 covers only invalid JSON.
- `_to_api_messages` (OpenAI) / the `user` role (`B`) has no scenario of its own, and unlike the Anthropic mapping a failing tool result's `is_error` flag is not passed on (only its JSON content); the spec does not say so.
- `create_default_app` / `TIMBER_MODEL` and `TIMBER_DB` defaults (`D`, `E`) have no scenario; for the scripted provider the key variable falls back to `ANTHROPIC_API_KEY` (`C`), which `spec.md` does not mention.
- `AnthropicProvider.complete` / a default `max_tokens` of 4096 and the non-streaming `shortcut:` (one delta per turn, also in OpenAI) are not stated as a requirement beyond AGENT-LOOP-034.S3.
- `run_agent` / a `ProviderUnavailable` raised by `provider.complete` (not the factory) is reported as `failed` with the class name like any provider error; the spec names it only for the factory path.
- `run_agent` / when the gate returns `INCONCLUSIVE` the run finishes `completed` (the `K5` "no" branch); VERIFY-010 states it, but its scenarios drive only `PASS`, `REPAIR` and a crashing gate.
- `run_agent` / check steps share the `step-<n>` counter with tool steps and do not count toward `max_tool_calls` (`open_step`, `run_gate`); the requirement says so, but no scenario asserts the tool-call count after a gated run.
- `run_agent.run_gate` / the `asyncio.CancelledError` branch (a cancel arriving while `gate.check` is awaited: the check step closes with `cancelled` and the error propagates to the outer handler) has no scenario; VERIFY-010.S8 covers only a cancel before the gate is called.
- `run_agent` / `decision.recorded` is emitted even if the very next `max_tool_calls` check ends the run before any step opens (a decision with no steps); AGENT-LOOP-101 does not say so.
- `run_agent.execute` / `revision_id` on a failed tool step is always `None` and an unknown tool falls back to the `design`/`redesign` phase (`tool` is `None`, so no hint); AGENT-LOOP-100/102 do not cover either branch.
- `run_agent.run_gate` / a gate step that errors (crash or cancel) is closed with `revision_id: None`; AGENT-LOOP-102 only covers the successful gate step.
- `run_agent` / the gate is skipped when no revision was created in this run (`K2`), including a run that only called `remove_part` on an unknown id; VERIFY-010.S2 covers the chat-only case only.
- `create_default_app` / the `TIMBER_WARMUP=off` branch and the `_warm_up` thread have no scenario (`tests/conftest.py` switches the warm-up off for the whole suite); `AGENT-LOOP-011` still lists only the `scripted` and `anthropic` providers although `openai` is accepted.
