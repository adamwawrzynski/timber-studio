import type { AgentEvent } from "../api/types";
import { t } from "../i18n/t";

export interface InspectorNode {
  id: string;
  seq: number;
  kind: "run" | "assistant" | "decision" | "step" | "revision" | "finish";
  label: string;
  status: "ok" | "error" | "running" | null;
  durationMs: number | null;
  input: unknown;
  output: unknown;
  error: string | null;
  children: InspectorNode[];
}

const node = (n: Pick<InspectorNode, "id" | "seq" | "kind" | "label"> & Partial<InspectorNode>): InspectorNode => ({ status: null, durationMs: null, input: null, output: null, error: null, children: [], ...n });

/** Event tree of one run: steps carry their decision and revision events as children; assistant text is one node per message. */
export function buildInspector(events: AgentEvent[]): InspectorNode[] {
  const roots: InspectorNode[] = [];
  const steps = new Map<string, InspectorNode>();
  const messages = new Map<string, InspectorNode>();
  const decisions = new Map<string, InspectorNode>();
  for (const e of events) {
    switch (e.type) {
      case "run.started":
        roots.push(node({ id: e.payload.user_message_id, seq: e.seq, kind: "run", label: t("inspector.runStarted"), input: { provider: e.payload.provider, model: e.payload.model } }));
        break;
      case "assistant.delta":
      case "assistant.message": {
        const id = e.payload.message_id;
        let n = messages.get(id);
        if (!n) roots.push((n = node({ id, seq: e.seq, kind: "assistant", label: t("inspector.assistant"), output: { text: "" } })));
        messages.set(id, n);
        const prev = (n.output as { text: string }).text;
        n.output = { text: e.type === "assistant.delta" ? prev + e.payload.text : e.payload.text };
        break;
      }
      case "decision.recorded": {
        const n = node({ id: e.payload.decision_id, seq: e.seq, kind: "decision", label: e.payload.text, output: { text: e.payload.text } });
        decisions.set(e.payload.decision_id, n);
        roots.push(n);
        break;
      }
      case "step.started": {
        const n = node({ id: e.payload.step_id, seq: e.seq, kind: "step", label: e.payload.name, status: "running", input: e.payload.input });
        const why = e.payload.decision_id ? decisions.get(e.payload.decision_id) : undefined;
        if (why) {
          roots.splice(roots.indexOf(why), 1); // shown under its step instead
          n.children.push(why);
        }
        steps.set(e.payload.step_id, n);
        roots.push(n);
        break;
      }
      case "step.finished": {
        const n = steps.get(e.payload.step_id);
        if (n) Object.assign(n, { status: e.payload.status, durationMs: e.payload.duration_ms, output: e.payload.output, error: e.payload.error });
        break;
      }
      case "revision.created": {
        const n = node({ id: e.payload.revision_id, seq: e.seq, kind: "revision", label: t("trace.revision", { n: e.payload.number }), output: { number: e.payload.number, summary: e.payload.summary, parts_changed: e.payload.parts_changed } });
        (steps.get(e.payload.step_id)?.children ?? roots).push(n);
        break;
      }
      case "run.finished":
        roots.push(node({ id: e.run_id, seq: e.seq, kind: "finish", label: t("inspector.runFinished"), status: e.payload.status === "completed" ? "ok" : e.payload.status === "failed" ? "error" : null, output: e.payload, error: e.payload.error }));
        break;
    }
  }
  return roots;
}

export type Filter = "all" | "model" | "tools" | "errors";

const flatten = (nodes: InspectorNode[]): InspectorNode[] => nodes.flatMap((n) => [n, ...flatten(n.children)]);

/** All keeps the tree; the others are flat lists in `seq` order. */
export function applyFilter(nodes: InspectorNode[], filter: Filter): InspectorNode[] {
  if (filter === "all") return nodes;
  const flat = flatten(nodes).sort((a, b) => a.seq - b.seq);
  const keep = {
    model: (n: InspectorNode) => n.kind === "assistant" || n.kind === "decision",
    tools: (n: InspectorNode) => n.kind === "step",
    errors: (n: InspectorNode) => (n.kind === "step" || n.kind === "finish") && n.status === "error",
  }[filter];
  return flat.filter(keep).map((n) => ({ ...n, children: [] }));
}

export const countNodes = (nodes: InspectorNode[]): number => flatten(nodes).length;
