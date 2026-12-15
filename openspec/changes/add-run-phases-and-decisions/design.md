## Decisions

- **Decision as its own event, not a field.** `decision.recorded` is appended before the first `step.started` of the model turn that produced it; steps of that turn point to it with `decision_id`. One decision per turn (parallel tool calls share it), so the text is not duplicated per step. The Trace "Agent decisions" lane can later render it directly. A turn with tool calls but no text records no decision (`decision_id: null`).
- **Phase from loop state, not from the model.** A `Tool` may pin `phase` (`get_project_summary` = `understand`, `verify_design` = `verify`). Mapping, evaluated when the step opens:
  - before any repair round: tool with a hint -> its hint; otherwise (mutating) -> `design`; gate check -> `verify`;
  - after a REPAIR verdict (repair round n >= 1): hint `understand` -> `diagnose`, hint `verify` or gate check -> `verify_again`, otherwise -> `redesign`.
  `plan` is reserved for `kind="plan"` steps (not emitted yet).
- **`revision_id` on `step.finished`** is the id of the revision the step created (mutating tool, same id as the following `revision.created`) or checked (gate: the project's current revision; `verify_design` tool: the same). Otherwise `null`.
- **Backward compatibility:** the new payload fields have defaults (`None`), so stored events written before this change validate unchanged; the web reducer treats missing fields as `null`.
- `phase` becomes a Literal of the seven names; this was always `null` before, so no stored event can violate it.
