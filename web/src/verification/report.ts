import type { CheckStatus, CheckView, StepView, VerificationReport, Verdict } from "../api/types";

const VERDICTS: readonly string[] = ["PASS", "REPAIR", "INCONCLUSIVE"] satisfies Verdict[];
const STATUSES: readonly string[] = [
  "PASS",
  "FAIL",
  "WARNING",
  "NOT_EVALUATED",
  "INCONCLUSIVE",
  "STALE",
] satisfies CheckStatus[];

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);

function parseCheck(raw: unknown): CheckView | null {
  if (!isObject(raw)) return null;
  const { check_id, status, required, message, part_ids } = raw;
  if (typeof check_id !== "string" || typeof status !== "string" || !STATUSES.includes(status)) return null;
  if (typeof required !== "boolean" || typeof message !== "string") return null;
  if (!Array.isArray(part_ids) || !part_ids.every((p) => typeof p === "string")) return null;
  return { check_id, status: status as CheckStatus, required, message, part_ids: part_ids as string[] };
}

/** Typed report from a step output or endpoint body; `null` for anything else (never throws). Extra fields are dropped. */
export function parseVerificationReport(output: unknown): VerificationReport | null {
  if (!isObject(output)) return null;
  const { revision_number, summary, verdict, stale, checks } = output;
  if (typeof revision_number !== "number" || typeof summary !== "string" || typeof stale !== "boolean") return null;
  if (typeof verdict !== "string" || !VERDICTS.includes(verdict) || !Array.isArray(checks)) return null;
  const parsed = checks.map(parseCheck);
  if (parsed.some((c) => c === null)) return null;
  return { revision_number, verdict: verdict as Verdict, stale, summary, checks: parsed as CheckView[] };
}

/** A finished `verify_design` step whose output is a report; the step `kind` (gate vs tool) is irrelevant. */
export const isVerificationStep = (step: StepView): boolean =>
  step.name === "verify_design" && step.status === "ok" && parseVerificationReport(step.output) !== null;
