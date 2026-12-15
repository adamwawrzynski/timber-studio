// Test-only: a small run that touches every Trace lane except Skills.
import type { AgentEvent, Usage } from "../api/types";

const base = { run_id: "run-1", project_id: "proj-1" };
export const ev = (seq: number, rest: object): AgentEvent =>
  ({ ...base, seq, ts: new Date(Date.UTC(2026, 11, 14, 10, 0, seq)).toISOString(), ...rest }) as AgentEvent;

export const usage: Usage = { input_tokens: 1200, output_tokens: 340, iterations: 2, tool_calls: 2 };

export const step = (seq: number, id: string, kind: string, name: string, over: { input?: object; output?: object; status?: string; ms?: number; error?: string | null; decision_id?: string } = {}): AgentEvent[] => [
  ev(seq, { type: "step.started", payload: { step_id: id, kind, name, phase: null, decision_id: over.decision_id ?? null, input: over.input ?? {} } }),
  ev(seq + 1, { type: "step.finished", payload: { step_id: id, status: over.status ?? "ok", output: over.output ?? {}, duration_ms: over.ms ?? 7, error: over.error ?? null } }),
];

/** Seq: 1 started, 2 decision, 3-4 tool, 5-6 check, 7 revision, 8 finished. */
export const sampleRun = (): AgentEvent[] => [
  ev(1, { type: "run.started", payload: { user_message_id: "m1", provider: "scripted", model: "s" } }),
  ev(2, { type: "decision.recorded", payload: { decision_id: "d1", text: "Start with the legs." } }),
  ...step(3, "step-1", "tool", "add_part", { decision_id: "d1", input: { part_id: "P-001" }, output: { summary: "Added P-001" } }),
  ...step(5, "step-2", "check", "verify_design", { ms: 250 }),
  ev(7, { type: "revision.created", payload: { revision_id: "rev-1", number: 1, summary: "Legs", step_id: "step-1", parts_changed: ["P-001"] } }),
  ev(8, { type: "run.finished", payload: { status: "completed", error: null, usage } }),
];
