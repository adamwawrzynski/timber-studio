import type { AgentEvent, RunView, StepView } from "../api/types";

export const initialRunState = (runId: string): RunView => ({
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
  events: [],
});

const patchStep = (steps: StepView[], id: string, patch: Partial<StepView>) =>
  steps.map((s) => (s.id === id ? { ...s, ...patch } : s));

function apply(state: RunView, event: AgentEvent): RunView {
  switch (event.type) {
    case "run.started":
      return { ...state, provider: event.payload.provider, model: event.payload.model, startedAt: event.ts };
    case "step.started": {
      const p = event.payload;
      const step: StepView = {
        id: p.step_id,
        kind: p.kind,
        name: p.name,
        phase: p.phase,
        decisionId: p.decision_id ?? null,
        revisionId: null,
        input: p.input,
        output: null,
        error: null,
        status: "running",
        durationMs: null,
      };
      return { ...state, steps: [...state.steps, step] };
    }
    case "step.finished": {
      const p = event.payload;
      return {
        ...state,
        steps: patchStep(state.steps, p.step_id, {
          status: p.status,
          output: p.output,
          error: p.error,
          durationMs: p.duration_ms,
          revisionId: p.revision_id ?? null,
        }),
      };
    }
    case "assistant.delta": {
      const { message_id: id, text } = event.payload;
      const prev = state.messages[id];
      return {
        ...state,
        messages: { ...state.messages, [id]: { text: (prev?.text ?? "") + text, final: false } },
        messageOrder: prev ? state.messageOrder : [...state.messageOrder, id],
      };
    }
    case "assistant.message": {
      const { message_id: id, text } = event.payload;
      return {
        ...state,
        messages: { ...state.messages, [id]: { text, final: true } },
        messageOrder: state.messages[id] ? state.messageOrder : [...state.messageOrder, id],
      };
    }
    case "decision.recorded":
      return { ...state, decisions: { ...state.decisions, [event.payload.decision_id]: { id: event.payload.decision_id, text: event.payload.text } } };
    case "revision.created": {
      const p = event.payload;
      const revision = { id: p.revision_id, number: p.number, summary: p.summary, stepId: p.step_id, partsChanged: p.parts_changed };
      return { ...state, revisions: [...state.revisions, revision] };
    }
    case "run.finished":
      return {
        ...state,
        status: event.payload.status,
        usage: event.payload.usage,
        error: event.payload.error,
        finishedAt: event.ts,
      };
    default:
      return state; // unknown (future) event type: only the cursor moves
  }
}

export function reduce(state: RunView, event: AgentEvent): RunView {
  if (event.seq <= state.lastSeq) return state;
  if (event.seq > state.lastSeq + 1) return { ...state, needsResync: true };
  const next = apply(state, event);
  const known = next !== state;
  return { ...next, lastSeq: event.seq, events: known ? [...next.events, event] : next.events };
}

export const foldEvents = (runId: string, events: AgentEvent[]): RunView =>
  events.reduce(reduce, initialRunState(runId));

export const runDurationMs = (run: RunView): number | null =>
  run.startedAt && run.finishedAt ? Date.parse(run.finishedAt) - Date.parse(run.startedAt) : null;
