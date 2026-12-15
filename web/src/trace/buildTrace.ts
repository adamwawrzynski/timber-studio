import type { AgentEvent, StepKind } from "../api/types";
import { summarize } from "../components/Chat/format";
import { t } from "../i18n/t";

export type LaneKey = "you" | "decisions" | "tools" | "skills" | "gate" | "revisions";
export const LANES: LaneKey[] = ["you", "decisions", "tools", "skills", "gate", "revisions"];

export interface TraceItem {
  lane: LaneKey;
  seq: number;
  name: string;
  detail: string;
  status: "ok" | "error" | "running";
  durationMs: number | null;
  /** Set for step items (they open the step drawer). */
  stepId?: string;
  /** Set for revision items (they link to History). */
  revisionNumber?: number;
}

export interface TraceModel {
  lanes: Record<LaneKey, TraceItem[]>;
  /** All items of all lanes in `seq` order. */
  items: TraceItem[];
}

const LANE_OF_KIND: Record<StepKind, LaneKey> = { tool: "tools", code: "tools", plan: "tools", ask: "tools", skill: "skills", check: "gate" };

/** Pure function of one run's events: the same events give the same model, live or reloaded. */
export function buildTrace(events: AgentEvent[]): TraceModel {
  const items: TraceItem[] = [];
  const steps = new Map<string, TraceItem>();
  for (const e of events) {
    switch (e.type) {
      case "run.started":
        items.push({ lane: "you", seq: e.seq, name: t("trace.you"), detail: "", status: "ok", durationMs: null });
        break;
      case "decision.recorded":
        items.push({ lane: "decisions", seq: e.seq, name: t("trace.decision"), detail: e.payload.text, status: "ok", durationMs: null });
        break;
      case "step.started": {
        const item: TraceItem = { lane: LANE_OF_KIND[e.payload.kind], seq: e.seq, name: e.payload.name, detail: "", status: "running", durationMs: null, stepId: e.payload.step_id };
        steps.set(e.payload.step_id, item);
        items.push(item);
        break;
      }
      case "step.finished": {
        const item = steps.get(e.payload.step_id);
        if (item) Object.assign(item, { status: e.payload.status, durationMs: e.payload.duration_ms, detail: e.payload.error ?? summarize(e.payload.output) });
        break;
      }
      case "revision.created":
        items.push({ lane: "revisions", seq: e.seq, name: t("trace.revision", { n: e.payload.number }), detail: e.payload.summary, status: "ok", durationMs: null, revisionNumber: e.payload.number });
        break;
    }
  }
  const lanes = Object.fromEntries(LANES.map((l) => [l, items.filter((i) => i.lane === l)])) as Record<LaneKey, TraceItem[]>;
  return { lanes, items };
}
