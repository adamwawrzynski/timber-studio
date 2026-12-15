## MODIFIED Requirements

### Requirement: AGENT-LOOP-043 — The prompt states verification and communication rules
`SYSTEM_PROMPT` SHALL tell the assistant to keep parts from overlapping, to call `verify_design` after designing or changing
and fix `REPAIR` findings, to call a design verified only when the last `verify_design` returned `PASS` (naming the checks
that were not evaluated), to call `assess_readiness` before planning or designing and ask the user about every gap it reports
(one `ask_user` per gap, with a preview where a picture helps) instead of assuming, to assume only after the user chose to
skip the questions (then stating each assumption and recording it as an `inferred` requirement), to reply in the language the
user writes in, and to answer in a concrete, calm tone that says what was done and checked.

#### Scenario: AGENT-LOOP-043.S1 — Verification discipline
- **WHEN** the prompt text is inspected
- **THEN** it mentions overlapping parts, `verify_design`, `REPAIR`, and that "verified" may be claimed only after `PASS` with unevaluated checks named

#### Scenario: AGENT-LOOP-043.S2 — Communication rules
- **WHEN** the prompt text is inspected
- **THEN** it mentions `assess_readiness`, asking about gaps with `ask_user` instead of assuming, assuming only after a skip and recording assumptions as `inferred` requirements, replying in the user's language, and a concrete calm tone without enthusiasm

### Requirement: AGENT-LOOP-082 — ask_user waits for the user without spending budget
The tool `ask_user` (`question`, optional `options`, optional `preview` of READINESS-004) SHALL await the answer delivered through the `QuestionBroker` for its run and return `{"answer": "<text>"}`, except for the reserved skip answer, which returns `{"answer": "skipped", "instruction": "<text>"}` (READINESS-003). While it waits no provider call SHALL happen, so `usage.iterations` and `usage.tool_calls` count the question as one call only. Cancelling the run while it waits SHALL end the run `cancelled` with no dangling step, and not receiving an answer within the configured timeout (default 3600 s) SHALL end the step with `status="error"` ("no answer was received") as an observation the agent can continue from. The question, the options and the preview SHALL be the `input` of the step, so a client can render them.

#### Scenario: AGENT-LOOP-082.S1 — The run waits, then continues with the answer
- **WHEN** a scripted run calls `ask_user`, the answer "oak" is delivered after the step started, and the model then ends the turn
- **THEN** the step `ask_user` is running until the answer, finishes `ok` with `output.answer == "oak"`, the next provider turn sees the answer, and the run's usage is two iterations and one tool call

#### Scenario: AGENT-LOOP-082.S2 — Cancel while waiting
- **WHEN** the run is cancelled while `ask_user` waits
- **THEN** the step finishes with `status="error"` and error "cancelled", and the run ends `cancelled`

#### Scenario: AGENT-LOOP-082.S3 — Timeout is an observation
- **WHEN** no answer arrives within the timeout (set to 0.05 s in the test)
- **THEN** the step finishes `error` with "no answer was received" and the run goes on to its next turn
