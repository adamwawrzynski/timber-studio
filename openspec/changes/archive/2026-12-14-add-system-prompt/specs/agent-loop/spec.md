## ADDED Requirements

### Requirement: AGENT-LOOP-040 — OpenAI provider sends a system prompt
`OpenAIProvider` SHALL accept an optional `system` prompt. When one is set, `complete` SHALL send it as the first chat message
with `role: "system"` followed by the history; when none is set, the request SHALL contain no system message.

#### Scenario: AGENT-LOOP-040.S1 — System prompt leads the request
- **WHEN** an `OpenAIProvider` built with `system="Be brief"` completes a turn for a history that starts with a user message
- **THEN** the request's `messages` start with `{"role": "system", "content": "Be brief"}` followed by the user message

#### Scenario: AGENT-LOOP-040.S2 — No system message without a prompt
- **WHEN** an `OpenAIProvider` built without `system` completes a turn
- **THEN** no message in the request has role `system`

### Requirement: AGENT-LOOP-041 — Default composition wires the system prompt
`create_default_app()` SHALL build the Anthropic and OpenAI providers with `system` set to `SYSTEM_PROMPT`
(`src/agent/prompts.py`), and SHALL build the scripted provider exactly as before, without any prompt.

#### Scenario: AGENT-LOOP-041.S1 — Anthropic receives the prompt
- **WHEN** the app is created with provider `anthropic` and the runner's provider factory is called
- **THEN** the provider is constructed with `system` equal to `SYSTEM_PROMPT`

#### Scenario: AGENT-LOOP-041.S2 — OpenAI receives the prompt
- **WHEN** the app is created with provider `openai` and the runner's provider factory is called
- **THEN** the provider is constructed with `system` equal to `SYSTEM_PROMPT`

#### Scenario: AGENT-LOOP-041.S3 — Scripted provider is unchanged
- **WHEN** the app is created with provider `scripted` and the runner's provider factory is called
- **THEN** it returns a `ScriptedProvider` and no system prompt is involved

### Requirement: AGENT-LOOP-042 — The prompt states the modelling conventions
`SYSTEM_PROMPT` SHALL state the coordinate convention the tools use (units are millimetres, the y axis points up, the floor is
`y = 0`, a part's position is the centre of its box) and the modelling limits (all parts are box-shaped, so other shapes are
approximated with boxes and the user is told; a part is changed by removing it and adding it again; geometry is built with
tools, never described in place of building it).

#### Scenario: AGENT-LOOP-042.S1 — Coordinates and units
- **WHEN** the prompt text is inspected
- **THEN** it mentions millimetres, that the y axis points up, the floor at `y = 0` and that a position is the centre of the box

#### Scenario: AGENT-LOOP-042.S2 — Box-only modelling and editing
- **WHEN** the prompt text is inspected
- **THEN** it says parts are box-shaped and other shapes are approximated and disclosed, that a part is edited by `remove_part` then `add_part`, and that tools are used instead of describing geometry

### Requirement: AGENT-LOOP-043 — The prompt states verification and communication rules
`SYSTEM_PROMPT` SHALL tell the assistant to keep parts from overlapping, to call `verify_design` after designing or changing
and fix `REPAIR` findings, to call a design verified only when the last `verify_design` returned `PASS` (naming the checks
that were not evaluated), to state reasonable assumptions instead of asking many questions, to reply in the language the user
writes in, and to answer in a concrete, calm tone that says what was done and checked.

#### Scenario: AGENT-LOOP-043.S1 — Verification discipline
- **WHEN** the prompt text is inspected
- **THEN** it mentions overlapping parts, `verify_design`, `REPAIR`, and that "verified" may be claimed only after `PASS` with unevaluated checks named

#### Scenario: AGENT-LOOP-043.S2 — Communication rules
- **WHEN** the prompt text is inspected
- **THEN** it mentions stating assumptions instead of asking many questions, replying in the user's language, and a concrete calm tone without enthusiasm
