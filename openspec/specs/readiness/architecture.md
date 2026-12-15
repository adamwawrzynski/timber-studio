# readiness — Code Paths

Diagram of `src/agent/readiness.py` (with the skip flag of `src/agent/questions.py`), annotated with the requirement IDs from `spec.md`
that cover each path. One diagram per function/class.

## `_Assess._positive`

```mermaid
flowchart TD
    A(["_Assess._positive(v)"]) --> B{"v is None?"}
    B -->|yes| C(["return None: dimensions unknown"])
    B -->|no| D{"any value <= 0 ?"}
    D -->|yes| E["raise ValueError: step ends error at validation"]
    D -->|no| F(["return v"])

    C -.->|"READINESS-001<br/>Scenario: Dimensions missing means not ready whatever the agent says"| R001[["READINESS-001"]]
    F -.->|"READINESS-001<br/>Scenario: Everything known means ready"| R001
```

## `ReadinessFlow`

Class: `_assess` is the body of `assess_readiness`, `guard` wraps the gated tools.

```mermaid
flowchart TD
    subgraph AS["_assess(args, ctx)"]
        A1(["_assess"]) --> A2["gaps = furniture_type if absent, overall_size_mm if absent, then args.missing"]
        A2 --> A3{"run skipped? (broker.is_skipped)"}
        A3 -->|yes| A4["ready[run] = True; return ready true, missing empty, assumed = gaps"]
        A3 -->|no| A5{"gaps empty?"}
        A5 -->|yes| A6["ready[run] = True; return ready true"]
        A5 -->|no| A7["ready[run] = False; return ready false, missing = gaps"]
    end
    subgraph GU["guard(tools) / guarded"]
        G1(["guard(tools)"]) --> G2{"tool name in GATED? (set_plan + MUTATING_TOOLS minus the exempt requirement/reference tools)"}
        G2 -->|no| G3["tool returned unchanged: reads, get_plan, ask_user, assess_readiness"]
        G2 -->|yes| G4["wrapped: guarded(args, ctx)"]
        G4 --> G5{"ready[run] or run skipped?"}
        G5 -->|yes| G6["return tool.run(args, ctx)"]
        G5 -->|no| G7["raise ReadinessRequired: readiness_required"]
    end

    A7 -.->|"READINESS-001<br/>Scenario: The agent's own gaps are kept after the harness items"| R001[["READINESS-001"]]
    A6 -.->|"READINESS-001<br/>Scenario: Everything known means ready"| R001
    A4 -.->|"READINESS-003<br/>Scenario: After a skip the assessment lists what was assumed"| R003[["READINESS-003"]]
    G7 -.->|"READINESS-002<br/>Scenario: An edit without an assessment is refused"| R002[["READINESS-002"]]
    G6 -.->|"READINESS-002<br/>Scenario: A ready assessment opens the gate"| R002
    G3 -.->|"READINESS-002<br/>Scenario: Not ready blocks planning but not reading"| R002
    G5 -.->|"READINESS-002<br/>Scenario: A later not-ready assessment blocks again"| R002
    G5 -.->|"READINESS-003<br/>Scenario: A skip answer unblocks editing"| R003
    A3 -.->|"READINESS-003<br/>Scenario: The skip does not carry over to the next run (per run id)"| R003
```

## `QuestionBroker.answer` / `ask_user_tool.run` (skip and preview)

```mermaid
flowchart TD
    subgraph AN["QuestionBroker.answer(run_id, text)"]
        N1(["answer"]) --> N2{"future exists and not done?"}
        N2 -->|no| N3["return False"]
        N2 -->|yes| N4{"text == __skip__ ?"}
        N4 -->|yes| N5["skipped.add(run_id)"]
        N4 -->|no| N6["no flag"]
        N5 --> N7["future.set_result(text), return True"]
        N6 --> N7
    end
    subgraph RU["ask_user_tool.run(args, ctx)"]
        U0(["args validated: preview is a list of at most 20 NewPart"]) --> U1["await broker.wait(run)"]
        U1 --> U2{"answer == __skip__ ?"}
        U2 -->|yes| U3["return answer skipped + instruction to propose and record inferred requirements"]
        U2 -->|no| U4["return the answer text"]
        U0 -->|"a preview part is invalid"| U5["step ends error, never waits"]
    end

    N5 -.->|"READINESS-003<br/>Scenario: A skip answer unblocks editing"| R003[["READINESS-003"]]
    U3 -.->|"READINESS-003<br/>Scenario: A skip answer unblocks editing"| R003
    U0 -.->|"READINESS-004<br/>Scenario: The preview is in the step input and changes nothing"| R004[["READINESS-004"]]
    U5 -.->|"READINESS-004<br/>Scenario: An invalid preview fails the step"| R004
```

## Known gaps

- `_Assess._positive` / `ValueError` (non-positive `overall_size_mm` fails validation) and the blank-string rejection of `furniture_type` and `missing` have no scenario in `spec.md` (READINESS-001 states the constraints in prose only).
- `ReadinessFlow.guard` / `G2` (exempt tools `add_requirement`, `update_requirement`, `set_reference_interpretation` pass without readiness) has no scenario.
- `QuestionBroker.answer` / `N2` (a skip answer for a run that is not waiting is rejected and sets no flag) has no scenario.
