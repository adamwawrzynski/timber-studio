import type { RunView } from "../../api/types";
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
