import { describe, expect, it } from "vitest";
import { verificationReport, verifyStep } from "../api/fixtures";
import { isVerificationStep, parseVerificationReport } from "./report";

describe("verification report parsing", () => {
  it("[WEB-FRONTEND-030.S1] a valid report parses, extra fields are ignored", () => {
    const output = {
      ...verificationReport({ verdict: "REPAIR" }),
      extra_top_level: 1,
      checks: [
        { check_id: "schema_validity", status: "PASS", required: true, message: "ok", part_ids: [], details: { x: 1 } },
        { check_id: "part_interference", status: "FAIL", required: true, message: "overlap", part_ids: ["P-001"] },
      ],
    };
    const report = parseVerificationReport(output);
    expect(report?.verdict).toBe("REPAIR");
    expect(report?.checks.map((c) => c.check_id)).toEqual(["schema_validity", "part_interference"]);
    expect(report?.checks[0]).not.toHaveProperty("details");
    expect(report).not.toHaveProperty("extra_top_level");
  });

  it("[WEB-FRONTEND-030.S2] anything that is not a report is null", () => {
    const good = verificationReport();
    const badCheck = { check_id: "c", status: "OK", required: true, message: "m", part_ids: [] };
    const inputs: unknown[] = [
      null,
      {},
      { ...good, verdict: "FAIL" },
      { ...good, checks: [badCheck] },
      { ...good, checks: "nope" },
    ];
    for (const input of inputs) expect(parseVerificationReport(input)).toBeNull();
  });

  it("[WEB-FRONTEND-030.S3] only successful verify_design steps with a report count", () => {
    expect(isVerificationStep(verifyStep({ kind: "check" }))).toBe(true);
    expect(isVerificationStep(verifyStep({ kind: "tool" }))).toBe(true);
    expect(isVerificationStep(verifyStep({ status: "error", output: null, error: "RuntimeError" }))).toBe(false);
    expect(isVerificationStep(verifyStep({ name: "add_part" }))).toBe(false);
    expect(isVerificationStep(verifyStep({ output: { summary: "not a report" } }))).toBe(false);
  });
});
