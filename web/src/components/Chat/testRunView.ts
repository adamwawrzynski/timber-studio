// Test-only helper: folds stored events into a RunView (a tiny stand-in for state/runReducer.ts, owned by group A).
import type { AgentEvent, RunView } from "../../api/types";

export function viewFromEvents(runId: string, events: AgentEvent[]): RunView {
  const run: RunView = {
    runId,
    status: "running",
    provider: null,
    model: null,
    steps: [],
    messages: {},
    messageOrder: [],
    revisions: [],
    decisions: {},
    usage: null,
    lastSeq: 0,
    startedAt: null,
    finishedAt: null,
    needsResync: false,
    error: null,
    events,
  };
  for (const e of events) {
    run.lastSeq = e.seq;
    if (e.type === "run.started") {
      run.provider = e.payload.provider;
      run.model = e.payload.model;
      run.startedAt = e.ts;
    } else if (e.type === "step.started") {
      run.steps.push({ id: e.payload.step_id, kind: e.payload.kind, name: e.payload.name, phase: e.payload.phase, decisionId: e.payload.decision_id ?? null, revisionId: null, input: e.payload.input, output: null, error: null, status: "running", durationMs: null });
    } else if (e.type === "step.finished") {
      const step = run.steps.find((s) => s.id === e.payload.step_id);
      if (step) Object.assign(step, { status: e.payload.status, output: e.payload.output, error: e.payload.error, durationMs: e.payload.duration_ms, revisionId: e.payload.revision_id ?? null });
    } else if (e.type === "assistant.delta" || e.type === "assistant.message") {
      const id = e.payload.message_id;
      if (!(id in run.messages)) run.messageOrder.push(id);
      const prev = run.messages[id]?.text ?? "";
      run.messages[id] =
        e.type === "assistant.delta" ? { text: prev + e.payload.text, final: false } : { text: e.payload.text, final: true };
    } else if (e.type === "decision.recorded") {
      run.decisions[e.payload.decision_id] = { id: e.payload.decision_id, text: e.payload.text };
    } else if (e.type === "revision.created") {
      run.revisions.push({ id: e.payload.revision_id, number: e.payload.number, summary: e.payload.summary, stepId: e.payload.step_id, partsChanged: e.payload.parts_changed });
    } else if (e.type === "run.finished") {
      run.status = e.payload.status;
      run.error = e.payload.error;
      run.usage = e.payload.usage;
      run.finishedAt = e.ts;
    }
  }
  return run;
}
