import type { RunView, StepView } from "../../api/types";
import { t } from "../../i18n/t";

/** Short result of a step: `output.summary` when it is a string, otherwise compact JSON cut to 60 chars. */
export function summarize(output: Record<string, unknown> | null): string {
  if (output === null) return "";
  if (typeof output.summary === "string") return output.summary;
  const json = JSON.stringify(output);
  return json.length > 60 ? `${json.slice(0, 59)}…` : json;
}

export const stepDuration = (ms: number | null) => (ms === null ? "" : t("run.stepDuration", { ms }));

export function runDuration(run: RunView): string {
  if (!run.startedAt || !run.finishedAt) return "";
  const ms = Date.parse(run.finishedAt) - Date.parse(run.startedAt);
  return t("run.duration", { s: (ms / 1000).toFixed(1) });
}

const relative = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

/** "3 hours ago", "yesterday"; an unparsable timestamp gives "". */
export function relativeTime(iso: string, now = Date.now()): string {
  const seconds = (Date.parse(iso) - now) / 1000;
  if (Number.isNaN(seconds)) return "";
  for (const [unit, size] of [["day", 86400], ["hour", 3600], ["minute", 60]] as const) {
    if (Math.abs(seconds) >= size) return relative.format(Math.round(seconds / size), unit);
  }
  return relative.format(0, "second");
}

export interface Phase {
  key: string;
  steps: StepView[];
  status: "running" | "error" | "ok";
}

// Until the backend names phases (`step.phase` is null), checks are "verify" and everything else "design".
const phaseOf = (s: StepView) => s.phase ?? (s.kind === "check" ? "verify" : "design");

/** Consecutive steps of the same phase form one stage: design → verify → design (repair) → verify reads as the run happened. */
export function groupPhases(steps: StepView[]): Phase[] {
  const phases: Phase[] = [];
  for (const step of steps) {
    const key = phaseOf(step);
    const last = phases[phases.length - 1];
    if (last?.key === key) last.steps.push(step);
    else phases.push({ key, steps: [step], status: "ok" });
  }
  for (const p of phases) {
    p.status = p.steps.some((s) => s.status === "error") ? "error" : p.steps.some((s) => s.status === "running") ? "running" : "ok";
  }
  return phases;
}

export const phaseDuration = (p: Phase) => {
  const ms = p.steps.reduce((sum, s) => sum + (s.durationMs ?? 0), 0);
  return ms >= 1000 ? t("run.duration", { s: (ms / 1000).toFixed(1) }) : t("run.stepDuration", { ms });
};

/** One sentence for a collapsed phase: the first sentence of its first recorded decision, else its last step's result. */
export function phaseSummary(p: Phase, decisions: RunView["decisions"]): string {
  const id = p.steps.find((s) => s.decisionId && decisions[s.decisionId])?.decisionId;
  const text = id ? decisions[id]!.text.trim() : "";
  if (text) return text.match(/^.*?[.!?](?=\s|$)/s)?.[0] ?? text;
  return summarize(p.steps[p.steps.length - 1]?.output ?? null);
}
