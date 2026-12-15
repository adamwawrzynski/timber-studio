// Builders for verification fixtures (add-verdict-ui). Overrides are shallow-merged.
import type { CheckView, StepView, VerificationReport } from "../types";

const CHECKS: CheckView[] = [
  { check_id: "schema_validity", status: "PASS", required: true, message: "All parts are valid.", part_ids: [] },
  { check_id: "geometry_validity", status: "PASS", required: true, message: "All solids are valid.", part_ids: [] },
  { check_id: "part_interference", status: "PASS", required: true, message: "No overlapping parts.", part_ids: [] },
  { check_id: "external_dimensions", status: "NOT_EVALUATED", required: false, message: "No target dimensions.", part_ids: [] },
];

export const verificationReport = (overrides: Partial<VerificationReport> = {}): VerificationReport => ({
  revision_number: 6,
  verdict: "PASS",
  stale: false,
  summary: "PASS - 3 of 3 required checks passed",
  checks: CHECKS.map((c) => ({ ...c, part_ids: [...c.part_ids] })),
  ...overrides,
});

/** A finished `verify_design` check step (what the completion gate emits); pass `output: null`/`status` for odd cases. */
export const verifyStep = (overrides: Partial<StepView> = {}): StepView => {
  const output = verificationReport() as unknown as Record<string, unknown>;
  return {
    id: "s-verify",
    kind: "check",
    name: "verify_design",
    phase: null,
    decisionId: null,
    revisionId: null,
    input: {},
    output,
    error: null,
    status: "ok",
    durationMs: 12,
    ...overrides,
  };
};
