# agent-loop — Code Paths

Diagram of `src/agent/loop.py`, `src/agent/runner.py`, `src/agent/state.py`, `src/agent/parts_ops.py`,
`src/agent/builtin_tools.py`, `src/agent/furniture_tools.py`, `src/agent/questions.py`, `src/agent/ports.py`,
`src/agent/testing.py`, `src/agent/providers/scripted.py`, `src/agent/providers/anthropic.py`,
`src/agent/providers/openai.py` and `src/app.py`,
annotated with the requirement IDs from `spec.md` that cover each path (and, for the completion gate and the demo
wiring, the `VERIFY-010` / `VERIFY-011` IDs from `openspec/specs/verification/spec.md`). One diagram per function/class.
The `verify_design` tool and the gate class itself are in `openspec/specs/verification/architecture.md`.

Not diagrammed (no branching logic): the dataclasses in `types.py`, `Tool`/`ToolContext` in `tools.py`, the
`ProjectState`/`ProjectHandle`/`LLMProvider`/`CompletionGate` protocols and the `GateOutcome` dataclass, `ProviderUnavailable`,
`PartNotFound`, `PartLocked.__init__` (builds the message AGENT-LOOP-070 requires), the pydantic input models of the furniture tools
(except the two validators below), `furniture_tools()` and `default_tools()` (plain lists of `Tool`), the three
`NotImplementedError` hook stubs of `PartMutations`, `EventRecorder` in `testing.py`, and the `SYSTEM_PROMPT` constant in
`prompts.py` (a string; its content is checked by AGENT-LOOP-042/043 and it is handed to the providers by `create_default_app`, AGENT-LOOP-041).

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
    O -- no --> P["results.append(await execute(call, decision_id)), a pending ask_user keeps the loop here without a provider call"]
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
    P -.->|"AGENT-LOOP-082<br/>Scenario: The run waits, then continues with the answer (two iterations, one tool call)"| R082[["AGENT-LOOP-082"]]
    CE -.->|"AGENT-LOOP-082<br/>Scenario: Cancel while waiting (run ends cancelled)"| R082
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
    B -.->|"AGENT-LOOP-082<br/>Scenario: The run waits, then continues with the answer (input carries question and options)"| R082[["AGENT-LOOP-082"]]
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

Runs one tool call as a `step.started` / `step.finished` pair. Tool bodies are diagrammed below (`_add_part`, `_edit`, `_add_joint`, `ask_user_tool.run`, ...); a `PartLocked`, `PartNotFound` or validation error raised by the port arrives here as a plain tool exception.

```mermaid
flowchart TD
    S(["execute(call, decision_id)"]) --> A["tool_calls += 1, tool = registry.get(name)"]
    A --> B["open_step kind tool, phase_of(tool.phase), decision_id"]
    B --> C{"tool registered ?"}
    C -- no --> X["raise LookupError unknown tool"]
    C -- yes --> D{"input passes model_validate ?"}
    D -- no --> V["pydantic ValidationError"]
    D -- yes --> E{"tool.run raises ?"}
    E -- yes --> T["tool exception: PartLocked, PartNotFound, ValueError, TimeoutError, ..."]
    E -- no --> F{"result is awaitable ?"}
    F -- yes --> G["output = await output"]
    F -- no --> H
    G -- "CancelledError" --> CX["close error with cancelled, re-raise"]
    G --> H["close ok with output, duration_ms and revision_id = ctx.revision.id or None"]
    X --> ERR["except Exception, message = str(exc) or class name"]
    V --> ERR
    T --> ERR
    ERR --> ERR2["close error with message, revision_id None, return ToolResult is_error, no revision.created"]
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
    ERR2 -.->|"AGENT-LOOP-070<br/>Scenario: remove_part of a locked part fails in a run and creates no revision"| R070[["AGENT-LOOP-070"]]
    ERR2 -.->|"AGENT-LOOP-080<br/>Scenario: A locked part cannot be moved by the agent"| R080[["AGENT-LOOP-080"]]
    ERR2 -.->|"AGENT-LOOP-082<br/>Scenario: Timeout is an observation"| R082[["AGENT-LOOP-082"]]
    CX -.->|"AGENT-LOOP-082<br/>Scenario: Cancel while waiting"| R082
    G -.->|"AGENT-LOOP-082<br/>Scenario: The run waits, then continues with the answer"| R082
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
    B -.->|"AGENT-LOOP-061<br/>Scenario: A keyless default run fails and designs nothing"| R061[["AGENT-LOOP-061"]]
    F -.->|"AGENT-LOOP-012<br/>Scenario: make_runner drives run_agent through the context"| R012
    D -.->|"AGENT-LOOP-036<br/>Scenario: Default budget applies"| R036[["AGENT-LOOP-036"]]
    P -.->|"AGENT-LOOP-036<br/>Scenario: Other factory errors propagate"| R036
    F -.->|"VERIFY-011<br/>Scenario: The scripted demo repairs itself and ends verified (gate reaches run_agent)"| V011[["VERIFY-011"]]
```

## `HandleProjectState`

Class: `ProjectState` port over the backend's per-run `ProjectHandle`. It only supplies the four hooks; every mutation rule comes from the `PartMutations` mixin (next section).

```mermaid
flowchart TD
    subgraph CP["current_parts"]
        CP1(["current_parts()"]) --> CP2{"handle.current_revision() is None ?"}
        CP2 -- yes --> CP3["return empty list"]
        CP2 -- no --> CP4["return copy of revision.parts"]
    end
    subgraph CR["current_revision"]
        CR1(["current_revision()"]) --> CR2["return handle.current_revision()"]
    end
    subgraph CM["_commit"]
        CM1(["_commit(run_id, summary, parts)"]) --> CM2["return handle.commit_revision(summary, parts), run_id is ignored"]
    end
    subgraph NP["_new_part_id"]
        NP1(["_new_part_id()"]) --> NP2["return handle.allocate_part_id()"]
    end

    CM2 -.->|"AGENT-LOOP-012<br/>Scenario: add_part commits one revision through the handle"| R012[["AGENT-LOOP-012"]]
    NP2 -.->|"AGENT-LOOP-012<br/>Scenario: add_part commits one revision through the handle"| R012
    CM2 -.->|"AGENT-LOOP-070<br/>Scenario: Both state implementations share the rules"| R070[["AGENT-LOOP-070"]]
    CP4 -.->|"AGENT-LOOP-004<br/>Scenario: Tools depend only on the port"| R004[["AGENT-LOOP-004"]]
```

## `find`

Part lookup shared by the mutation rules and by the furniture tools.

```mermaid
flowchart TD
    S(["find(parts, part_id)"]) --> A{"a part has this id ?"}
    A -- yes --> B["return that part"]
    A -- no --> C["raise PartNotFound"]

    C -.->|"AGENT-LOOP-070<br/>Scenario: update_part is guarded and validated at the port (unknown id)"| R070[["AGENT-LOOP-070"]]
    C -.->|"AGENT-LOOP-012<br/>Scenario: remove_part of an unknown id commits nothing"| R012[["AGENT-LOOP-012"]]
    C -.->|"AGENT-LOOP-004<br/>Scenario: remove_part of an unknown id"| R004[["AGENT-LOOP-004"]]
    C -.->|"AGENT-LOOP-081<br/>Scenario: Locked, unknown or identical parts are rejected (unknown id)"| R081[["AGENT-LOOP-081"]]
```

## `apply_changes`

Returns a new part list with the changes applied; raises before returning, so no caller can commit a partial edit.

```mermaid
flowchart TD
    S(["apply_changes(parts, changes)"]) --> L["next part_id, fields in changes"]
    L --> F["part = find(parts, part_id), PartNotFound if unknown"]
    F --> A{"part.locked ?"}
    A -- yes --> B["raise PartLocked"]
    A -- no --> C{"fields contain id or locked ?"}
    C -- yes --> D["raise ValueError id, locked cannot be changed"]
    C -- no --> M{"more changed parts ?"}
    M -- yes --> L
    M -- no --> V["new list: each changed part = Part.model_validate(old dump merged with its fields), others untouched"]
    V -- "invalid value" --> E["pydantic ValidationError"]
    V --> R(["return new list"])

    B -.->|"AGENT-LOOP-070<br/>Scenario: update_part is guarded and validated at the port (locked part)"| R070[["AGENT-LOOP-070"]]
    D -.->|"AGENT-LOOP-070<br/>Scenario: update_part is guarded and validated at the port (id or locked changed)"| R070
    E -.->|"AGENT-LOOP-070<br/>Scenario: update_part is guarded and validated at the port (size_mm 0)"| R070
    B -.->|"AGENT-LOOP-080<br/>Scenario: A locked part cannot be moved by the agent"| R080[["AGENT-LOOP-080"]]
    E -.->|"AGENT-LOOP-080<br/>Scenario: resize, rename and set_material change one field set each (non-positive size)"| R080
    R -.->|"AGENT-LOOP-080<br/>Scenario: move_part moves absolutely or relatively (atomic multi-part change)"| R080
    B -.->|"AGENT-LOOP-081<br/>Scenario: Locked, unknown or identical parts are rejected (locked with_part)"| R081[["AGENT-LOOP-081"]]
```

## `remove`

Drops a part and its joint records on the other parts. Refuses when the part, or a part it is joined to, is locked.

```mermaid
flowchart TD
    S(["remove(parts, part_id)"]) --> A["part = find(parts, part_id), PartNotFound if unknown"]
    A --> B{"part.locked ?"}
    B -- yes --> X["raise PartLocked(part_id)"]
    B -- no --> C["partners = with_part ids of the removed part's own joints"]
    C --> D{"a part in partners is locked ?"}
    D -- yes --> Y["raise PartLocked(that partner)"]
    D -- no --> E["every other part goes through _without_joints_to(part, part_id)"]
    E --> R(["return list without the removed part"])

    X -.->|"AGENT-LOOP-070<br/>Scenario: remove_part of a locked part fails in a run and creates no revision"| R070[["AGENT-LOOP-070"]]
    Y -.->|"AGENT-LOOP-081<br/>Scenario: Removing a part removes its joints from the partner (locked partner refused)"| R081[["AGENT-LOOP-081"]]
    E -.->|"AGENT-LOOP-081<br/>Scenario: Removing a part removes its joints from the partner (unlocked partner)"| R081
    A -.->|"AGENT-LOOP-004<br/>Scenario: remove_part of an unknown id"| R004[["AGENT-LOOP-004"]]
```

## `_without_joints_to`

Strips the joint records that name a removed part from one part.

```mermaid
flowchart TD
    S(["_without_joints_to(part, other_id)"]) --> A["kept = joints whose with_part is not other_id"]
    A --> B{"len(kept) == len(joints) ?"}
    B -- yes --> C["return the same part object, untouched"]
    B -- no --> D["return part.model_copy with joints = kept"]

    D -.->|"AGENT-LOOP-081<br/>Scenario: Removing a part removes its joints from the partner"| R081[["AGENT-LOOP-081"]]
```

## `PartMutations`

Class (mixin used by `HandleProjectState` and `InMemoryProjectState`): add, update and remove on top of the `current_parts`, `_commit` and `_new_part_id` hooks. The rules live in `apply_changes` and `remove` above.

```mermaid
flowchart TD
    subgraph UPS["update_parts"]
        U1(["update_parts(changes, run_id, summary)"]) --> U2["parts = apply_changes(current_parts, changes)"]
        U2 -- "PartNotFound, PartLocked, ValueError, ValidationError" --> U3["propagates, _commit never reached"]
        U2 --> U4["revision = _commit(run_id, summary, parts)"]
        U4 --> U5(["return the changed parts in the order of changes, and the revision"])
    end
    subgraph UP["update_part"]
        P1(["update_part(part_id, changes, ...)"]) --> P2["update_parts with one entry, unpack the single part"]
        P2 --> P3(["return part and revision"])
    end
    subgraph APS["add_parts"]
        A1(["add_parts(specs, run_id, summary)"]) --> A2["each spec: Part with id = _new_part_id()"]
        A2 --> A3["revision = _commit(current_parts plus new parts)"]
        A3 --> A4(["return new parts and revision"])
    end
    subgraph AP["add_part"]
        B1(["add_part(spec, ...)"]) --> B2["add_parts with one spec, unpack"]
        B2 --> B3(["return part and revision"])
    end
    subgraph RP["remove_part"]
        R1(["remove_part(part_id, run_id, summary)"]) --> R2["parts = remove(current_parts, part_id)"]
        R2 -- "PartNotFound, PartLocked" --> R3["propagates, _commit never reached"]
        R2 --> R4["return _commit(run_id, summary, parts)"]
    end

    U3 -.->|"AGENT-LOOP-070<br/>Scenario: update_part is guarded and validated at the port (no revision committed)"| R070[["AGENT-LOOP-070"]]
    R3 -.->|"AGENT-LOOP-070<br/>Scenario: remove_part of a locked part fails in a run and creates no revision"| R070
    U4 -.->|"AGENT-LOOP-070<br/>Scenario: Both state implementations share the rules"| R070
    R3 -.->|"AGENT-LOOP-012<br/>Scenario: remove_part of an unknown id commits nothing"| R012[["AGENT-LOOP-012"]]
    A3 -.->|"AGENT-LOOP-012<br/>Scenario: add_part commits one revision through the handle"| R012
    U4 -.->|"AGENT-LOOP-080<br/>Scenario: move_part moves absolutely or relatively (one revision per call)"| R080[["AGENT-LOOP-080"]]
    A3 -.->|"AGENT-LOOP-080<br/>Scenario: duplicate_part creates a pattern in one revision"| R080
    A3 -.->|"AGENT-LOOP-004<br/>Scenario: add_part creates a revision"| R004[["AGENT-LOOP-004"]]
    U4 -.->|"AGENT-LOOP-081<br/>Scenario: One revision, two mirrored records"| R081[["AGENT-LOOP-081"]]
    R4 -.->|"AGENT-LOOP-081<br/>Scenario: Removing a part removes its joints from the partner"| R081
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
    A -- "PartLocked, the part or a joined partner" --> Y["propagates, ctx.revision stays None, becomes a tool error"]
    A --> B["ctx.revision = revision, ctx.parts_changed = part id only"]
    B --> C["return removed id and revision number"]

    X -.->|"AGENT-LOOP-004<br/>Scenario: remove_part of an unknown id"| R004[["AGENT-LOOP-004"]]
    A -.->|"AGENT-LOOP-004<br/>Scenario: Tools depend only on the port"| R004
    Y -.->|"AGENT-LOOP-070<br/>Scenario: remove_part of a locked part fails in a run and creates no revision"| R070[["AGENT-LOOP-070"]]
    Y -.->|"AGENT-LOOP-081<br/>Scenario: Removing a part removes its joints from the partner (locked partner refused)"| R081[["AGENT-LOOP-081"]]
```

## `_get_project_summary`

```mermaid
flowchart TD
    S(["_get_project_summary(args, ctx)"]) --> A["parts = ctx.project.current_parts()"]
    A --> B["return id, name, size_mm per part, no revision set"]

    B -.->|"AGENT-LOOP-004<br/>Scenario: get_project_summary is read-only"| R004[["AGENT-LOOP-004"]]
    A -.->|"AGENT-LOOP-004<br/>Scenario: Tools depend only on the port"| R004
```

## `_Move._exactly_one`

Validator on the `move_part` input.

```mermaid
flowchart TD
    S(["_exactly_one()"]) --> A{"position_mm is None equals delta_mm is None ?"}
    A -- yes --> B["raise ValueError give exactly one of position_mm and delta_mm"]
    A -- no --> C["return the model"]

    B -.->|"AGENT-LOOP-080<br/>Scenario: move_part moves absolutely or relatively (both, neither)"| R080[["AGENT-LOOP-080"]]
```

## `_Resize._positive`

Validator on the `resize_part` input.

```mermaid
flowchart TD
    S(["_positive(size_mm)"]) --> A{"any dimension <= 0 ?"}
    A -- yes --> B["raise ValueError size_mm must be positive"]
    A -- no --> C["return size_mm"]

    B -.->|"AGENT-LOOP-080<br/>Scenario: resize, rename and set_material change one field set each (non-positive size)"| R080[["AGENT-LOOP-080"]]
```

## `_done`

Shared success tail of the furniture tools.

```mermaid
flowchart TD
    S(["_done(ctx, changed, revision, out)"]) --> A["ctx.revision = revision, ctx.parts_changed = changed ids"]
    A --> B["return out plus revision number"]

    A -.->|"AGENT-LOOP-080<br/>Scenario: duplicate_part creates a pattern in one revision (parts_changed lists the new ids)"| R080[["AGENT-LOOP-080"]]
    A -.->|"AGENT-LOOP-004<br/>Scenario: add_part creates a revision (revision.created follows)"| R004[["AGENT-LOOP-004"]]
```

## `_edit`

Single-part edit used by `move_part`, `resize_part`, `rename_part` and `set_material`.

```mermaid
flowchart TD
    S(["_edit(ctx, part_id, changes, summary)"]) --> A["ctx.project.update_part(part_id, changes, run_id, summary)"]
    A -- "PartNotFound, PartLocked, ValidationError" --> X["propagates, ctx.revision stays None, becomes a tool error"]
    A --> B["return _done(ctx, part_id as the only changed id, revision, changes echoed in the output)"]

    X -.->|"AGENT-LOOP-080<br/>Scenario: A locked part cannot be moved by the agent"| R080[["AGENT-LOOP-080"]]
    X -.->|"AGENT-LOOP-070<br/>Scenario: update_part is guarded and validated at the port"| R070[["AGENT-LOOP-070"]]
    B -.->|"AGENT-LOOP-080<br/>Scenario: resize, rename and set_material change one field set each"| R080
    A -.->|"AGENT-LOOP-080<br/>Scenario: Tools depend only on the port (changes go through update_part)"| R080
```

## `_move`

```mermaid
flowchart TD
    S(["_move(args, ctx)"]) --> A{"args.position_mm given ?"}
    A -- yes --> D["changes = position_mm as given"]
    A -- no --> B["current = find(current_parts, part_id).position_mm, PartNotFound if unknown"]
    B --> C["position = current + delta_mm per axis"]
    C --> D
    D --> E["return _edit(position_mm change, summary Move id)"]

    D -.->|"AGENT-LOOP-080<br/>Scenario: move_part moves absolutely or relatively (absolute branch)"| R080[["AGENT-LOOP-080"]]
    C -.->|"AGENT-LOOP-080<br/>Scenario: move_part moves absolutely or relatively (relative branch)"| R080
```

## `_resize`

```mermaid
flowchart TD
    S(["_resize(args, ctx)"]) --> A["return _edit(size_mm change only, so position_mm keeps the centre)"]

    A -.->|"AGENT-LOOP-080<br/>Scenario: resize, rename and set_material change one field set each"| R080[["AGENT-LOOP-080"]]
```

## `_rename`

```mermaid
flowchart TD
    S(["_rename(args, ctx)"]) --> A["return _edit(name change)"]

    A -.->|"AGENT-LOOP-080<br/>Scenario: resize, rename and set_material change one field set each"| R080[["AGENT-LOOP-080"]]
```

## `_set_material`

```mermaid
flowchart TD
    S(["_set_material(args, ctx)"]) --> A{"args.color given ?"}
    A -- yes --> B["changes = material and color"]
    A -- no --> C["changes = material only"]
    B --> D["return _edit(changes, summary Set material of id)"]
    C --> D

    B -.->|"AGENT-LOOP-080<br/>Scenario: resize, rename and set_material change one field set each (with color)"| R080[["AGENT-LOOP-080"]]
    C -.->|"AGENT-LOOP-080<br/>Scenario: resize, rename and set_material change one field set each (without color)"| R080
```

## `_duplicate`

```mermaid
flowchart TD
    S(["_duplicate(args, ctx)"]) --> A["source = find(current_parts, part_id), PartNotFound if unknown"]
    A --> B["for i in 1..count: NewPart copying kind, size, rotation, material, color and taper, name = source name i+1, position = source position + i times offset_mm"]
    B --> C["ctx.project.add_parts(specs, summary Duplicate id xcount)"]
    C --> D["return _done(all new ids as changed ids, part_ids in the output)"]

    A -.->|"AGENT-LOOP-080<br/>Scenario: A locked part may be duplicated (requirement text only, no scenario)"| R080[["AGENT-LOOP-080"]]
    B -.->|"AGENT-LOOP-080<br/>Scenario: duplicate_part creates a pattern in one revision (copies are unlocked, no joints)"| R080
    D -.->|"AGENT-LOOP-080<br/>Scenario: duplicate_part creates a pattern in one revision"| R080
```

## `_add_joint`

```mermaid
flowchart TD
    S(["_add_joint(args, ctx)"]) --> A{"part_id == with_part ?"}
    A -- yes --> X["raise ValueError a joint needs two different parts"]
    A -- no --> B["parts = current_parts, a = find(part_id), b = find(with_part), PartNotFound if either is unknown"]
    B --> C["joint_id = J-nnn, one above the highest numeric suffix over all joints of all parts"]
    C --> D{"kind == tenon ?"}
    D -- yes --> E["roles = tenon on a, mortise on b"]
    D -- no --> F["roles = hole on both"]
    E --> G["mirrored Joint records, same id, with_part pointing at the other part"]
    F --> G
    G --> H["ctx.project.update_parts for both parts, joints appended"]
    H -- "PartLocked on either part" --> Y["propagates, no revision"]
    H --> I["return _done(both ids, revision, joint_id)"]

    X -.->|"AGENT-LOOP-081<br/>Scenario: Locked, unknown or identical parts are rejected (identical)"| R081[["AGENT-LOOP-081"]]
    B -.->|"AGENT-LOOP-081<br/>Scenario: Locked, unknown or identical parts are rejected (unknown id)"| R081
    Y -.->|"AGENT-LOOP-081<br/>Scenario: Locked, unknown or identical parts are rejected (locked with_part)"| R081
    C -.->|"AGENT-LOOP-081<br/>Scenario: One revision, two mirrored records (J-001, then J-002)"| R081
    E -.->|"AGENT-LOOP-081<br/>Scenario: One revision, two mirrored records (tenon, mortise)"| R081
    F -.->|"AGENT-LOOP-081<br/>Scenario: One revision, two mirrored records (hole, hole)"| R081
    H -.->|"AGENT-LOOP-081<br/>Scenario: One revision, two mirrored records"| R081
    Y -.->|"AGENT-LOOP-070<br/>Scenario: update_part is guarded and validated at the port (lock rules apply to every named part)"| R070[["AGENT-LOOP-070"]]
```

## `QuestionBroker`

Class: one pending question per run; `wait` is awaited by `ask_user`, `answer` is called by the HTTP answer endpoint (BACKEND-API-045).

```mermaid
flowchart TD
    subgraph W["wait"]
        W1(["wait(run_id)"]) --> W2["future = loop.create_future(), waiting[run_id] = future"]
        W2 --> W3["return await future"]
        W3 -- "answer set, or CancelledError, or the caller's timeout" --> W4["finally: waiting.pop(run_id)"]
    end
    subgraph IW["is_waiting / is_skipped"]
        I1(["is_waiting(run_id)"]) --> I2["return run_id in waiting"]
        I3(["is_skipped(run_id)"]) --> I4["return run_id in skipped"]
    end
    subgraph AN["answer"]
        A1(["answer(run_id, text)"]) --> A2{"future exists and not done ?"}
        A2 -- no --> A3["return False"]
        A2 -- yes --> A5{"text == __skip__ ?"}
        A5 -- yes --> A6["skipped.add(run_id) (READINESS-003)"]
        A5 -- no --> A4
        A6 --> A4["future.set_result(text), return True"]
    end

    W3 -.->|"AGENT-LOOP-082<br/>Scenario: The run waits, then continues with the answer"| R082[["AGENT-LOOP-082"]]
    A4 -.->|"AGENT-LOOP-082<br/>Scenario: The run waits, then continues with the answer"| R082
    W4 -.->|"AGENT-LOOP-082<br/>Scenario: Cancel while waiting (nothing left pending)"| R082
```

## `ask_user_tool.run`

Body of the `ask_user` tool; the tool itself is registered by `create_default_app` with the shared `QuestionBroker`.

```mermaid
flowchart TD
    S(["run(args, ctx): input validated first, preview = at most 20 NewPart (READINESS-004)"]) --> A["enter asyncio.timeout(timeout_s), default 3600 s"]
    A --> B["answer = await broker.wait(ctx.run_id), no provider call meanwhile"]
    B -- "answer delivered" --> B2{"answer == __skip__ ?"}
    B2 -- yes --> C2["return answer skipped + instruction (READINESS-003)"]
    B2 -- no --> C["return answer dict"]
    B -- "timeout expires" --> T["raise TimeoutError no answer was received"]
    B -- "asyncio.CancelledError" --> CX["propagates to execute, which closes the step with cancelled"]

    C -.->|"AGENT-LOOP-082<br/>Scenario: The run waits, then continues with the answer"| R082[["AGENT-LOOP-082"]]
    CX -.->|"AGENT-LOOP-082<br/>Scenario: Cancel while waiting"| R082
    T -.->|"AGENT-LOOP-082<br/>Scenario: Timeout is an observation"| R082
    A -.->|"AGENT-LOOP-032<br/>Scenario: Async tool is awaited"| R032[["AGENT-LOOP-032"]]
```

## `InMemoryProjectState`

Class (test double over the same `PartMutations` rules): used by `ScriptedProvider` runs without a backend and by AGENT-LOOP-070.S3.

```mermaid
flowchart TD
    subgraph CP["current_parts, current_revision"]
        CP1(["current_parts()"]) --> CP2["return copy of parts"]
        CR1(["current_revision()"]) --> CR2{"revisions empty ?"}
        CR2 -- yes --> CR3["return None"]
        CR2 -- no --> CR4["return the last revision"]
    end
    subgraph NP["_new_part_id"]
        NP1(["_new_part_id()"]) --> NP2["P-nnn from a counter, counter += 1"]
    end
    subgraph CM["_commit"]
        CM1(["_commit(run_id, summary, parts)"]) --> CM2{"parts is not None ?"}
        CM2 -- yes --> CM3["self.parts = copy of parts"]
        CM2 -- no --> CM4
        CM3 --> CM4["number = len(revisions) + 1, append Revision rev-number with the current parts"]
        CM4 --> CM5(["return the revision"])
    end

    CM4 -.->|"AGENT-LOOP-070<br/>Scenario: Both state implementations share the rules"| R070[["AGENT-LOOP-070"]]
    CM4 -.->|"AGENT-LOOP-008<br/>Scenario: Plant-stand scenario (increasing revision numbers)"| R008[["AGENT-LOOP-008"]]
    CP2 -.->|"AGENT-LOOP-004<br/>Scenario: Tools depend only on the port"| R004[["AGENT-LOOP-004"]]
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
        I1(["AnthropicProvider(api_key, model, client, system, max_tokens)"]) --> I2{"client injected ?"}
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
        I1(["OpenAIProvider(api_key, model, client, system)"]) --> I2{"client injected ?"}
        I2 -- yes --> I8["self._client = client"]
        I2 -- no --> I3{"api_key or env OPENAI_API_KEY ?"}
        I3 -- no --> I4["raise ProviderUnavailable, message without key material"]
        I3 -- yes --> I5{"openai package importable ?"}
        I5 -- no --> I6["raise ProviderUnavailable package not installed"]
        I5 -- yes --> I7["client = openai.AsyncOpenAI(api_key)"]
        I7 --> I8
    end
    subgraph CM["complete"]
        C1(["complete(messages, tool_specs, on_text)"]) --> C2["api_messages = mapped chat messages"]
        C2 --> CS{"system prompt set ?"}
        CS -- yes --> CS1["insert system message first"]
        CS -- no --> C2B
        CS1 --> C2B["request = model, api_messages"]
        C2B --> C3{"tool_specs non-empty ?"}
        C3 -- yes --> C4["request.tools = one function tool per spec"]
        C3 -- no --> C5
        C4 --> C5["log request, response = await client.chat.completions.create(request)"]
        C5 -- "API error" --> C6["log the exception, re-raise, run_agent reports class name"]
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
    CS1 -.->|"AGENT-LOOP-040<br/>Scenario: System prompt leads the request"| R040[["AGENT-LOOP-040"]]
    CS -.->|"AGENT-LOOP-040<br/>Scenario: No system message without a prompt"| R040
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

## `_env`

```mermaid
flowchart TD
    S(["_env(name)"]) --> A["os.environ.get(name) or None"]
    A --> B(["return value, an empty string counts as unset"])

    A -.->|"AGENT-LOOP-050<br/>Scenario: TIMBER_ENV_FILE names another file; empty means unset"| R050[["AGENT-LOOP-050"]]
```

## `_switch`

```mermaid
flowchart TD
    S(["_switch(name)"]) --> A["value = lower-case env name, default on"]
    A --> B{"value is on or off ?"}
    B -- no --> X["raise ValueError naming the variable, value never echoed"]
    B -- yes --> C["return value == on"]

    X -.->|"AGENT-LOOP-052<br/>Scenario: An unknown switch value fails startup"| R052[["AGENT-LOOP-052"]]
    C -.->|"AGENT-LOOP-052<br/>Scenario: Switch values are case-insensitive"| R052
    X -.->|"AGENT-LOOP-054<br/>Scenario: A bad setting next to a key does not leak the key"| R054[["AGENT-LOOP-054"]]
```

## `_budget`

```mermaid
flowchart TD
    S(["_budget()"]) --> L["next Budget field, name = TIMBER_FIELD upper case"]
    L --> A{"env name unset or empty ?"}
    A -- yes --> N{"more fields ?"}
    A -- no --> B["value = int(raw), a non-integer counts as 0"]
    B --> C{"value <= 0 ?"}
    C -- yes --> X["raise ValueError naming the variable, value never echoed"]
    C -- no --> D["limits[field] = value"]
    D --> N
    N -- yes --> L
    N -- no --> R(["return Budget(limits), unset fields keep their defaults"])

    D -.->|"AGENT-LOOP-051<br/>Scenario: Budget limits are applied"| R051[["AGENT-LOOP-051"]]
    A -.->|"AGENT-LOOP-051<br/>Scenario: Budget limits are applied (unset keeps the default)"| R051
    X -.->|"AGENT-LOOP-051<br/>Scenario: An invalid budget value fails startup"| R051
    X -.->|"AGENT-LOOP-054<br/>Scenario: A bad setting next to a key does not leak the key"| R054[["AGENT-LOOP-054"]]
```

## `create_default_app`

Default composition from environment variables, including the inner provider `factory`, the kernel, the gate, the warm-up thread, the tool list and the shared `QuestionBroker`.

```mermaid
flowchart TD
    S(["create_default_app()"]) --> D0["load_dotenv(TIMBER_ENV_FILE or cwd .env, override False), configure logging"]
    D0 --> A{"env TIMBER_PROVIDER set and non-empty ?"}
    A -- yes --> A1["provider = that value"]
    A -- no --> A2{"ANTHROPIC_API_KEY set and OPENAI_API_KEY not ?"}
    A2 -- yes --> A3["provider = anthropic"]
    A2 -- no --> A4["provider = openai, never scripted by default"]
    A1 --> B{"provider is scripted, anthropic or openai ?"}
    A3 --> B
    A4 --> B
    B -- no --> X["raise ValueError naming TIMBER_PROVIDER at startup, message repeats the given value"]
    B -- yes --> C["key var and default model by provider: ANTHROPIC_API_KEY or OPENAI_API_KEY, scripted falls back to ANTHROPIC_API_KEY"]
    C --> D["api_key = env key var or None, model = env TIMBER_MODEL or provider default"]
    D --> E["db_path = env TIMBER_DB or data/timber.db, budget = _budget(), verify and warmup = _switch(...), create db parent directory"]
    E --> F{"provider is anthropic or openai ?"}
    F -- yes --> G["factory builds AnthropicProvider or OpenAIProvider(api_key, model, system = SYSTEM_PROMPT) at run time"]
    F -- no --> H["factory = ScriptedProvider.plant_stand, no prompt"]
    G --> K0["kernel = CadQueryKernel(), config = VerifyConfig()"]
    H --> K0
    K0 --> K1{"verify switch is off ?"}
    K1 -- yes --> K2["gate = None, verify_design stays registered"]
    K1 -- no --> K3["gate = VerificationGate(kernel, config)"]
    K2 --> W{"warmup switch is off ?"}
    K3 --> W
    W -- no --> W1["start a daemon thread running _warm_up(kernel)"]
    W -- yes --> Q
    W1 --> Q["questions = QuestionBroker()"]
    Q --> I["create_app(db_path, Settings(...), kernel, store, questions, runner = make_runner(factory, guard_tools(default_tools + furniture_tools + ask_user_tool(questions) + verify_design_tool + requirement_tools + reference_tools), budget, gate))"]
    I --> J(["return app, no provider constructed at startup"])

    A1 -.->|"AGENT-LOOP-060<br/>Scenario: An explicit provider wins"| R060[["AGENT-LOOP-060"]]
    A3 -.->|"AGENT-LOOP-060<br/>Scenario: Only an Anthropic key"| R060
    A4 -.->|"AGENT-LOOP-060<br/>Scenario: No provider and no key"| R060
    A2 -.->|"AGENT-LOOP-060<br/>Scenario: Both keys prefer OpenAI"| R060
    A -.->|"AGENT-LOOP-060<br/>Scenario: An empty provider counts as unset"| R060
    D0 -.->|"AGENT-LOOP-050<br/>Scenario: Values from .env are used"| R050[["AGENT-LOOP-050"]]
    D0 -.->|"AGENT-LOOP-050<br/>Scenario: The real environment wins over .env"| R050
    D0 -.->|"AGENT-LOOP-050<br/>Scenario: A missing .env is fine"| R050
    D -.->|"AGENT-LOOP-053<br/>Scenario: Default and overridden chat model"| R053[["AGENT-LOOP-053"]]
    E -.->|"AGENT-LOOP-051<br/>Scenario: Budget limits are applied"| R051[["AGENT-LOOP-051"]]
    E -.->|"AGENT-LOOP-052<br/>Scenario: An unknown switch value fails startup"| R052[["AGENT-LOOP-052"]]
    H -.->|"AGENT-LOOP-011<br/>Scenario: Explicit scripted app runs end to end over HTTP"| R011[["AGENT-LOOP-011"]]
    G -.->|"AGENT-LOOP-011<br/>Scenario: Anthropic provider without a key fails cleanly"| R011
    J -.->|"AGENT-LOOP-011<br/>Scenario: Anthropic provider without a key fails cleanly (app still starts)"| R011
    X -.->|"AGENT-LOOP-021<br/>Scenario: Unknown provider still fails at startup"| R021[["AGENT-LOOP-021"]]
    G -.->|"AGENT-LOOP-021<br/>Scenario: OpenAI without a key fails the run cleanly"| R021
    D -.->|"AGENT-LOOP-021<br/>Scenario: Key present is reported"| R021
    G -.->|"AGENT-LOOP-041<br/>Scenario: Anthropic receives the prompt, OpenAI receives the prompt"| R041[["AGENT-LOOP-041"]]
    H -.->|"AGENT-LOOP-041<br/>Scenario: Scripted provider is unchanged"| R041
    G -.->|"AGENT-LOOP-061<br/>Scenario: A keyless default run fails and designs nothing"| R061[["AGENT-LOOP-061"]]
    I -.->|"AGENT-LOOP-083<br/>Scenario: Tool specs and endpoint exist in the default app"| R083[["AGENT-LOOP-083"]]
    Q -.->|"AGENT-LOOP-083<br/>Scenario: Tool specs and endpoint exist in the default app (one broker shared with the answer endpoint)"| R083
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

## Known gaps

- `remove` / `D` (the locked-partner check): only the joints recorded on the removed part are checked, but `E` strips the joint records from every part. A locked part that holds a one-sided joint to the removed part (no mirror record on the removed part) is neither checked nor protected, so its record is edited; AGENT-LOOP-081 says "any part joined to the removed one" and no scenario covers non-mirrored joints.
- `PartMutations.update_parts` / `apply_changes` / `V`: `Part` ignores unknown fields, so a change with a misspelt field (or an empty `changes` dict) validates, commits a revision and changes nothing; AGENT-LOOP-070.S2 covers only invalid values and `id`/`locked`. The furniture tools never pass such changes.
- `PartMutations.add_parts` / `A3`: an empty `specs` list commits an empty revision; the tools bound `count` to 1..20 but the port rule is not stated in the spec.
- `_add_joint` / `C`: the joint id counts only numeric suffixes (`isdigit`), so a joint with a non-numeric id is ignored when picking the next id; no scenario. `_add_joint` also does not check that the two parts touch or overlap the stated `position_mm` although the tool description says "touching parts"; AGENT-LOOP-081 states no geometric precondition.
- `_add_joint` / `G`: a second joint between the same two parts or a `Joint` the model rejects is only caught by pydantic at construction; AGENT-LOOP-081 lists only the unknown, locked and identical cases.
- `_duplicate` / `A`: duplicating a locked part is stated in AGENT-LOOP-080's requirement text, and the unknown-id failure in its closing sentence, but no scenario drives either.
- `_Rename`, `_Material` and `_Duplicate` input models (empty name, malformed `color`, `count` bounds other than 0 and 21) fail validation in `execute` (`V`); only `count 0/21` and a non-positive `resize_part` size have scenarios.
- `_edit` / `B`: the output echoes the applied `changes` next to `revision`; no requirement fixes the step output of the edit tools.
- `QuestionBroker.answer` / `A3` (no pending question or an already completed future returns `False`) and `is_waiting` belong to the endpoint (BACKEND-API-045, 409); AGENT-LOOP-083.S1 asserts only the 404 for an unknown run. `wait` overwrites a pending future of the same `run_id`; the loop calls tools sequentially so it cannot happen, and no scenario states it.
- `ask_user_tool.run` / `CX`: a cancel while waiting works only because the supervisor cancels the asyncio task; the `cancelled()` callable is not polled during the wait, so a flag-only cancellation is noticed after the answer or the timeout. AGENT-LOOP-082.S2 does not say which mechanism it relies on.
- `ask_user_tool.run` / `_Ask`: `question` must be non-empty and `options` holds at most 8 entries; neither bound has a scenario.
- `InMemoryProjectState._commit` / `CM2` (the `parts is None` branch) is unreachable through `PartMutations`, which always passes the parts; it is a leftover of the old demo and has no requirement.
- `HandleProjectState._commit` ignores `run_id`; the handle attributes the revision to its own run, which the spec states only as "commit exactly one revision" (AGENT-LOOP-012).
- `create_default_app` / `X`: the `ValueError` for an unknown provider repeats the offending value (`got {provider!r}`), while AGENT-LOOP-054 says no startup error contains the value of the offending variable; AGENT-LOOP-021.S3 only requires the message to mention `TIMBER_PROVIDER`.
- `create_default_app` / `C`: for the scripted provider the key variable falls back to `ANTHROPIC_API_KEY` (so `has_key` follows that variable), which `spec.md` does not mention; `TIMBER_DB` default and the `TIMBER_WARMUP=off` / `_warm_up` thread have no scenario (`tests/conftest.py` switches the warm-up off for the whole suite).
- `OpenAIProvider.__init__` / `I2` (injected client) and `I6` (package missing) have no scenario; AGENT-LOOP-020.S3 covers only the missing key.
- `OpenAIProvider.complete` / `C3` (no `tools` key when `tool_specs` is empty), `C6` (the exception is logged with its traceback before it is re-raised) and the empty `content` of an assistant message have no scenario.
- `_parse_arguments` / `E` (valid JSON that is not an object) has no scenario; AGENT-LOOP-020.S2 covers only invalid JSON.
- `_to_api_messages` (OpenAI) / the `user` role (`B`) has no scenario of its own, and unlike the Anthropic mapping a failing tool result's `is_error` flag is not passed on (only its JSON content); the spec does not say so.
- `AnthropicProvider.complete` / a default `max_tokens` of 4096 and the non-streaming `shortcut:` (one delta per turn, also in OpenAI) are not stated as a requirement beyond AGENT-LOOP-034.S3.
- `run_agent` / a `ProviderUnavailable` raised by `provider.complete` (not the factory) is reported as `failed` with the class name like any provider error; the spec names it only for the factory path.
- `run_agent` / when the gate returns `INCONCLUSIVE` the run finishes `completed` (the `K5` "no" branch); VERIFY-010 states it, but its scenarios drive only `PASS`, `REPAIR` and a crashing gate.
- `run_agent` / check steps share the `step-<n>` counter with tool steps and do not count toward `max_tool_calls` (`open_step`, `run_gate`); the requirement says so, but no scenario asserts the tool-call count after a gated run.
- `run_agent.run_gate` / the `asyncio.CancelledError` branch (a cancel arriving while `gate.check` is awaited: the check step closes with `cancelled` and the error propagates to the outer handler) has no scenario; VERIFY-010.S8 covers only a cancel before the gate is called.
- `run_agent` / `decision.recorded` is emitted even if the very next `max_tool_calls` check ends the run before any step opens (a decision with no steps); AGENT-LOOP-101 does not say so.
- `run_agent.execute` / `revision_id` on a failed tool step is always `None` and an unknown tool falls back to the `design`/`redesign` phase (`tool` is `None`, so no hint); AGENT-LOOP-100/102 do not cover either branch.
- `run_agent.run_gate` / a gate step that errors (crash or cancel) is closed with `revision_id: None`; AGENT-LOOP-102 only covers the successful gate step.
- `run_agent` / the gate is skipped when no revision was created in this run (`K2`), including a run that only called `remove_part` on an unknown id or a failing mutating tool; VERIFY-010.S2 covers the chat-only case only.
- `create_default_app` / the `TIMBER_WARMUP=off` branch and the `_warm_up` thread have no scenario (`tests/conftest.py` switches the warm-up off for the whole suite); `AGENT-LOOP-011` still lists only the `scripted` and `anthropic` providers although `openai` is accepted.
