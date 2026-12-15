import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { verificationReport } from "../../api/fixtures";
import type { AgentEvent, CheckView } from "../../api/types";
import { Chat } from "./Chat";
import { Composer } from "./Composer";
import { RunCard } from "./RunCard";
import { expandRuns } from "./testHarness";
import { viewFromEvents } from "./testRunView";

const base = { run_id: "run-1", project_id: "proj-1" };
let seq = 0;
const ev = (rest: object) =>
  ({ ...base, seq: ++seq, ts: new Date(Date.UTC(2026, 11, 14, 10, 0, 0, seq * 10)).toISOString(), ...rest }) as AgentEvent;
const usage = { input_tokens: 1, output_tokens: 1, iterations: 1, tool_calls: 1 };

type StepOpts = { id: string; kind?: string; name?: string; phase?: string | null; decision?: string; status?: "ok" | "error"; output?: object; rev?: string };
function step(o: StepOpts): AgentEvent[] {
  return [
    ev({ type: "step.started", payload: { step_id: o.id, kind: o.kind ?? "tool", name: o.name ?? "add_part", phase: o.phase ?? "design", decision_id: o.decision ?? null, input: {} } }),
    ev({ type: "step.finished", payload: { step_id: o.id, status: o.status ?? "ok", output: o.output ?? { summary: `done ${o.id}` }, duration_ms: 5, error: o.status === "error" ? "boom" : null, revision_id: o.rev ?? null } }),
  ];
}
const run = (middle: AgentEvent[], status: "completed" | "running" = "completed") => {
  seq = 0;
  const head = ev({ type: "run.started", payload: { user_message_id: "m1", provider: "scripted", model: "s" } });
  const events = [head, ...middle.map((e) => ({ ...e, seq: ++seq }) as AgentEvent)];
  if (status === "completed") events.push(ev({ type: "run.finished", payload: { status: "completed", error: null, usage } }));
  return viewFromEvents("run-1", events);
};
const decision = (id: string, text: string) => ev({ type: "decision.recorded", payload: { decision_id: id, text } });
const revision = (stepId: string) => ev({ type: "revision.created", payload: { revision_id: "rev-1", number: 1, summary: "s", step_id: stepId, parts_changed: ["P-001"] } });
const report = (verdict: "PASS" | "REPAIR", checks?: CheckView[], stale = false) => ({ ...verificationReport({ verdict, stale, ...(checks ? { checks } : {}) }) }) as unknown as object;
const gate = (id: string, output: object) => step({ id, kind: "check", name: "verify_design", phase: "verify", output });

describe("chat header and related strip", () => {
  const props = { transcript: [], useRunFeed: () => { throw new Error("unused"); }, onReportRun: () => {}, onOpenStep: () => {}, composer: { onSend: async () => true, onStop: () => {}, sending: false, running: false, alert: null } };

  it("[WEB-FRONTEND-130.S1] the autonomy mode is read-only text", () => {
    render(<Chat {...props} />);
    const mode = screen.getByText("Agentic");
    expect(mode.closest("button, a, input, select, [role=button]")).toBeNull();
  });

  it("[WEB-FRONTEND-130.S2] the Related strip exists only when supplied", async () => {
    const { rerender } = render(<Chat {...props} />);
    expect(screen.queryByText(/requirement/)).toBeNull();
    const onReq = vi.fn();
    const onRef = vi.fn();
    rerender(<Chat {...props} related={{ requirements: 3, references: 1, onOpenRequirements: onReq, onOpenReferences: onRef }} />);
    await userEvent.click(screen.getByRole("button", { name: "3 requirements" }));
    await userEvent.click(screen.getByRole("button", { name: "1 reference" }));
    expect([onReq.mock.calls.length, onRef.mock.calls.length]).toEqual([1, 1]);
  });
});

describe("stop", () => {
  it("[WEB-FRONTEND-131.S1] Stop announces Stopping in a status region", async () => {
    const onStop = vi.fn();
    render(<Composer onSend={async () => true} onStop={onStop} sending={false} running={true} alert={null} />);
    await userEvent.click(screen.getByRole("button", { name: "Stop" }));
    expect(onStop).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status")).toHaveTextContent("Stopping…");
  });
});

describe("run card extras", () => {
  const events = [...step({ id: "step-1" })];

  it("[WEB-FRONTEND-132.S1] footer lists the six line types; View trace only with a handler", async () => {
    const view = run(events);
    const { rerender } = render(<RunCard run={view} number={1} onOpenStep={() => {}} />);
    await expandRuns();
    const legend = screen.getByRole("list", { name: "Line types" });
    expect(within(legend).getAllByRole("listitem").map((li) => li.textContent)).toEqual(["Skill", "Tool", "Code", "Check", "Plan", "Question"]);
    expect(legend.querySelectorAll("svg")).toHaveLength(6);
    expect(screen.queryByRole("button", { name: "View trace" })).toBeNull();
    const onViewTrace = vi.fn();
    rerender(<RunCard run={view} number={1} onOpenStep={() => {}} onViewTrace={onViewTrace} />);
    fireEvent.click(screen.getByRole("button", { name: "View trace" }));
    expect(onViewTrace).toHaveBeenCalledWith("run-1");
  });

  it("[WEB-FRONTEND-133.S1] a completed phase is one line: status, kind icons, one-sentence summary", () => {
    const view = run([decision("dec-1", "I'll add a base. Then legs."), ...step({ id: "step-1", decision: "dec-1" })]);
    render(<RunCard run={view} number={1} onOpenStep={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: /Run #1/ })); // open the run container only
    const header = document.querySelector(".phase__header") as HTMLElement;
    expect(header).toHaveAttribute("aria-expanded", "false");
    expect(within(header).getByText("I'll add a base.")).toBeInTheDocument();
    expect(within(header).queryByText(/Then legs/)).toBeNull();
    expect(within(header).getByText("Tool")).toBeInTheDocument();
    expect(header.querySelectorAll("svg").length).toBeGreaterThan(1);
    expect(screen.queryByRole("button", { name: /add_part/ })).toBeNull();
  });

  it("[WEB-FRONTEND-133.S2] failures and the current phase stay open; a manual toggle overrides", () => {
    const failed = run([...step({ id: "step-1", status: "error" }), ...step({ id: "step-2", phase: "verify", kind: "check", name: "verify_design" })]);
    const { unmount } = render(<RunCard run={failed} number={1} onOpenStep={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: /Run #1/ }));
    const headers = () => Array.from(document.querySelectorAll<HTMLElement>(".phase__header")).map((h) => h.getAttribute("aria-expanded"));
    expect(headers()).toEqual(["true", "false"]);
    fireEvent.click(document.querySelector(".phase__header") as HTMLElement);
    expect(headers()).toEqual(["false", "false"]);
    unmount();
    const running = run([...step({ id: "step-1" }), ...step({ id: "step-2", phase: "verify", kind: "check", name: "verify_design" })], "running");
    render(<RunCard run={running} number={1} onOpenStep={() => {}} />);
    expect(headers()).toEqual(["false", "true"]);
  });
});

describe("run outcome", () => {
  const withReport = (verdict: "PASS" | "REPAIR", extra: AgentEvent[] = []) =>
    run([...step({ id: "step-1", rev: "rev-1" }), revision("step-1"), ...gate("step-2", report(verdict)), ...extra]);

  it("[WEB-FRONTEND-134.S1] Verified only when the gate said PASS", () => {
    const labels = [withReport("PASS"), withReport("REPAIR"), run(step({ id: "step-1", name: "get_project_summary" }))].map((v) => {
      const { container, unmount } = render(<RunCard run={v} number={1} onOpenStep={() => {}} />);
      const text = container.querySelector(".run__outcome")?.textContent ?? "";
      unmount();
      return text;
    });
    expect(labels[0]).toMatch(/^Verified/);
    expect(labels[1]).toMatch(/^Not fully verified/);
    expect(labels[2]).not.toMatch(/erified/);
  });

  it("[WEB-FRONTEND-134.S2] strength analysis is reported as not run when a revision was made", () => {
    const made = render(<RunCard run={withReport("PASS")} number={1} onOpenStep={() => {}} />);
    expect(screen.getByText("Strength analysis was not run.")).toBeInTheDocument();
    made.unmount();
    render(<RunCard run={run(step({ id: "step-1", name: "get_project_summary" }))} number={1} onOpenStep={() => {}} />);
    expect(screen.queryByText("Strength analysis was not run.")).toBeNull();
  });
});
