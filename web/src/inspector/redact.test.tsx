import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { viewFromEvents } from "../components/Chat/testRunView";
import { ev, step } from "../trace/testEvents";
import { TraceView } from "../trace/TraceView";
import { InspectorView } from "./InspectorView";
import { RedactedText } from "./RedactedText";
import { redact } from "./redact";

const show = (value: unknown) => render(<pre data-testid="out"><RedactedText text={JSON.stringify(redact(value), null, 2)} /></pre>);

describe("redact", () => {
  it("[WEB-FRONTEND-183.S1] a key-like string is not rendered", async () => {
    const input = { api_key: "sk-abc123secret", note: "uses Bearer abcdef0123456789abcdef0123456789" };
    show(input);
    expect(screen.getByTestId("out")).toHaveTextContent(/uses\s+redacted/);
    // the same data inside the real views: step input, output summary, error and decision text
    const run = viewFromEvents("run-1", [
      ev(1, { type: "decision.recorded", payload: { decision_id: "d1", text: "use sk-abc123secret" } }),
      ...step(2, "step-1", "tool", "call_api", { input, output: { summary: input.note }, status: "error", error: "Bearer abcdef0123456789abcdef0123456789 rejected" }),
    ]);
    render(<TraceView run={run} onOpenStep={() => {}} onBack={() => {}} />);
    render(<InspectorView run={run} onBack={() => {}} />);
    await userEvent.click(screen.getAllByRole("button", { name: /call_api/ })[1]!);
    const dom = document.body.innerHTML;
    expect(dom).not.toContain("sk-abc123secret");
    expect(dom).not.toContain("abcdef0123456789abcdef0123456789");
    expect(screen.getAllByLabelText("redacted").length).toBeGreaterThanOrEqual(4);
  });

  it("[WEB-FRONTEND-183.S2] ordinary text is untouched", () => {
    show({ part_id: "P-003", width_mm: 800 });
    expect(screen.getByTestId("out")).toHaveTextContent('"part_id": "P-003"');
    expect(screen.getByTestId("out")).toHaveTextContent('"width_mm": 800');
    expect(screen.queryByLabelText("redacted")).toBeNull();
  });
});
