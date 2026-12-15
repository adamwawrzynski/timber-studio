import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { RunView, StepView } from "../api/types";
import { ApprovalCallout } from "./ApprovalCallout";
import { needsApproval } from "./approval";
import { toolCallsUsed } from "./budget";
import { BudgetMeter } from "./BudgetMeter";
import { LiveAgentOffNotice } from "./LiveAgentOffNotice";
import { raiseLimitThenContinue } from "./raise";
import { composerDisabled } from "../components/Chat/states/config";

const step = (id: string, over: Partial<StepView> = {}): StepView => ({
  id, kind: "tool", name: "add_part", phase: null, decisionId: null, revisionId: null, input: {}, output: null, error: null, status: "ok", durationMs: 1, ...over,
});
const run = (steps: StepView[]) => ({ runId: "r1", steps }) as unknown as RunView;

describe("budget meter, approval and raise", () => {
  it("[SETTINGS-008.S1] the meter reads used / limit and exposes progressbar values", () => {
    const view = run([step("a"), step("b"), step("c"), step("d", { kind: "check" })]);
    expect(toolCallsUsed(view)).toBe(3);
    render(<BudgetMeter used={3} limit={20} />);
    expect(screen.getByText("Tool calls 3 / 20")).toBeInTheDocument();
    const bar = screen.getByRole("progressbar");
    expect(bar).toHaveAttribute("aria-valuenow", "3");
    expect(bar).toHaveAttribute("aria-valuemax", "20");
    expect(bar).toHaveAttribute("aria-valuemin", "0");
  });

  it("[SETTINGS-008.S2] approving calls the approvals endpoint, then continues", async () => {
    const order: string[] = [];
    const api = { grantApproval: vi.fn(async () => void order.push("grant")) };
    const view = run([step("a", { status: "error", error: "approval_required: ask the user" })]);
    expect(needsApproval(view)).toBe(true);
    expect(needsApproval(run([step("a", { status: "error", error: "boom" })]))).toBe(false);
    render(<ApprovalCallout projectId="p1" api={api} onContinue={() => void order.push("continue")} />);
    await userEvent.click(screen.getByRole("button", { name: "Approve and continue" }));
    expect(api.grantApproval).toHaveBeenCalledWith("p1");
    expect(order).toEqual(["grant", "continue"]);
  });

  it("[SETTINGS-008.S3] Raise limit calls the raise endpoint before the continuation", async () => {
    const order: string[] = [];
    await raiseLimitThenContinue({ raiseBudget: vi.fn(async () => (order.push("raise"), { max_iterations: 16, max_tool_calls: 40, raised: true })) }, () => void order.push("continue"));
    expect(order).toEqual(["raise", "continue"]);
  });
});

describe("live agent off", () => {
  it("explains replay-only deployments and disables the composer", () => {
    const off = { provider: "scripted", has_key: true, capabilities: { live_agent: false, byok: true, custom_code: false } } as const;
    render(<LiveAgentOffNotice config={off} />);
    expect(screen.getByRole("status")).toHaveTextContent("This deployment replays recorded runs only; the live agent is turned off.");
    expect(composerDisabled(off)).toBe(true);
    expect(composerDisabled({ provider: "scripted", has_key: true })).toBe(false);
  });
});
