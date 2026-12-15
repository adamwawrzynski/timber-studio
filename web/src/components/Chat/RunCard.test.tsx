import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { fixtures, verificationReport } from "../../api/fixtures";
import type { AgentEvent } from "../../api/types";
import { RunCard } from "./RunCard";
import { StatusBadge } from "./StatusBadge";
import { expandRuns } from "./testHarness";
import { viewFromEvents } from "./testRunView";

const base = { run_id: "run-1", project_id: "proj-1" };
const ev = (seq: number, ms: number, rest: object) =>
  ({ ...base, seq, ts: new Date(Date.UTC(2026, 11, 14, 10, 0, 0, ms)).toISOString(), ...rest }) as AgentEvent;

const twoSteps: AgentEvent[] = [
  ev(1, 0, { type: "run.started", payload: { user_message_id: "m1", provider: "scripted", model: "s" } }),
  ev(2, 10, { type: "step.started", payload: { step_id: "step-1", kind: "tool", name: "add_part", phase: null, input: {} } }),
  ev(3, 20, { type: "step.finished", payload: { step_id: "step-1", status: "ok", output: { summary: "Added P-001 Leg" }, duration_ms: 7, error: null } }),
  ev(4, 30, { type: "step.started", payload: { step_id: "step-2", kind: "tool", name: "add_part", phase: null, input: {} } }),
  ev(5, 40, { type: "step.finished", payload: { step_id: "step-2", status: "ok", output: { summary: "Added P-002 Top" }, duration_ms: 9, error: null } }),
  ev(6, 2500, { type: "run.finished", payload: { status: "completed", error: null, usage: { input_tokens: 1, output_tokens: 1, iterations: 1, tool_calls: 2 } } }),
];

const card = async (events: AgentEvent[], number = 1) => {
  render(<RunCard run={viewFromEvents("run-1", events)} number={number} onOpenStep={() => {}} />);
  await expandRuns(); // finished phases are collapsed by default
};

describe("run card", () => {
  it("[WEB-FRONTEND-006.S1] shows the header and one line per step in event order", async () => {
    await card(twoSteps);
    expect(screen.getByRole("heading", { name: "Run #1" })).toBeInTheDocument();
    const header = screen.getByRole("heading", { name: "Run #1" }).parentElement as HTMLElement;
    expect(within(header).getByText("completed")).toBeInTheDocument();
    expect(within(header).getByText("2.5 s")).toBeInTheDocument();
    const lines = screen.getAllByRole("button", { name: /add_part/ });
    expect(lines).toHaveLength(2);
    expect(lines[0]).not.toHaveTextContent("Added P-001 Leg"); // step output lives in the drawer, not on the line
    expect(lines[0]).toHaveTextContent("7 ms");
    expect(lines[0]).toHaveTextContent("ok");
    expect(lines[0]?.querySelector("svg")).not.toBeNull();
    expect(lines[1]).not.toHaveTextContent("Added P-002 Top");
  });

  it("[WEB-FRONTEND-006.S2] error steps stay expanded as alerts and running steps show a spinner", async () => {
    await card([
      ...fixtures.run.errorStep.events.slice(0, 3),
      ev(10, 500, { type: "step.started", payload: { step_id: "step-2", kind: "tool", name: "add_part", phase: null, input: {} } }),
    ]);
    expect(screen.getByRole("alert")).toHaveTextContent("part P-999 not found");
    const running = screen.getAllByRole("button", { name: /add_part/ })[0] as HTMLElement;
    expect(running).toHaveTextContent("running");
    expect(running.querySelector("svg")).not.toBeNull();
    expect(running.closest("[aria-live='polite']")).not.toBeNull();
  });

  it("[WEB-FRONTEND-006.S3] a revision.created event adds no line under its step", async () => {
    await card(fixtures.run.success.events);
    expect(screen.queryByText(/saved/)).toBeNull();
  });
});

describe("run card layout", () => {
  it("collapses finished work, keeps failures open, and puts the answer in its own bubble", async () => {
    const answer = ev(7, 2600, { type: "assistant.message", payload: { message_id: "m1", text: "Done." } });
    render(<RunCard run={viewFromEvents("run-1", [...twoSteps.slice(0, 5), answer, twoSteps[5]!])} number={1} onOpenStep={() => {}} />);
    expect(screen.queryByRole("button", { name: /add_part/ })).toBeNull(); // completed run starts collapsed
    expect(screen.getByText("Done.").closest("article")).toBeNull(); // the answer is outside the run container
    await expandRuns();
    expect(screen.getByRole("button", { name: /1 Design/ })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByRole("button", { name: /add_part/ })).toHaveLength(2);
  });

  it("keeps a failed phase expanded without any click", () => {
    render(<RunCard run={viewFromEvents("run-1", fixtures.run.errorStep.events.slice(0, 3))} number={1} onOpenStep={() => {}} />);
    expect(screen.getByRole("button", { name: /1 Design/ })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });
});

describe("status badge", () => {
  it("[WEB-FRONTEND-015.S2] every status has a shape icon and a distinct text label", async () => {
    const labels = (["running", "ok", "error", "cancelled"] as const).map((status) => {
      const { container, unmount } = render(<StatusBadge status={status} />);
      expect(container.querySelector("svg")).not.toBeNull();
      const text = container.textContent ?? "";
      unmount();
      return text;
    });
    expect(labels.every((l) => l.length > 0)).toBe(true);
    expect(new Set(labels).size).toBe(4);
  });

  const verifyEvents = (stepId: string, report: object, rest: object = {}): AgentEvent[] => [
    ev(2, 10, { type: "step.started", payload: { step_id: stepId, kind: "check", name: "verify_design", phase: null, input: {} } }),
    ev(3, 20, { type: "step.finished", payload: { step_id: stepId, status: "ok", output: report, duration_ms: 5, error: null, ...rest } }),
  ];
  const started = ev(1, 0, { type: "run.started", payload: { user_message_id: "m1", provider: "scripted", model: "s" } });

  it("[WEB-FRONTEND-032.S1] the verdict pill appears next to the summary and the line still opens the drawer", async () => {
    const opened: string[] = [];
    const report = verificationReport({ summary: "PASS - 4 of 4 required checks passed" });
    render(<RunCard run={viewFromEvents("run-1", [started, ...verifyEvents("v1", report)])} number={1} onOpenStep={(s) => opened.push(s.id)} />);
    await expandRuns();
    const line = screen.getByRole("button", { name: /verify_design/ });
    expect(line).not.toHaveTextContent("PASS - 4 of 4 required checks passed");
    expect(within(line).getByText("Pass")).toBeInTheDocument();
    line.click();
    expect(opened).toEqual(["v1"]);
  });

  it("[WEB-FRONTEND-032.S2] repair then pass in one run keeps each line's own verdict", async () => {
    const repair = verificationReport({ verdict: "REPAIR", revision_number: 5, summary: "REPAIR - part_interference: overlap" });
    const pass = verificationReport({ revision_number: 6 });
    await card([started, ...verifyEvents("v1", repair), ...verifyEvents("v2", pass).map((e, i) => ({ ...e, seq: 4 + i }))]);
    const lines = screen.getAllByRole("button", { name: /verify_design/ });
    expect(lines).toHaveLength(2);
    expect(within(lines[0]!).getByText("Needs repair")).toBeInTheDocument();
    expect(within(lines[1]!).getByText("Pass")).toBeInTheDocument();
    expect(within(lines[0]!).queryByText("Stale")).toBeNull();
  });

  it("[WEB-FRONTEND-032.S3] running, errored and ordinary steps have no pill", async () => {
    await card([
      started,
      ev(2, 10, { type: "step.started", payload: { step_id: "r", kind: "check", name: "verify_design", phase: null, input: {} } }),
      ev(3, 20, { type: "step.started", payload: { step_id: "e", kind: "check", name: "verify_design", phase: null, input: {} } }),
      ev(4, 30, { type: "step.finished", payload: { step_id: "e", status: "error", output: null, duration_ms: 3, error: "RuntimeError" } }),
      ev(5, 40, { type: "step.started", payload: { step_id: "a", kind: "tool", name: "add_part", phase: null, input: {} } }),
      ev(6, 50, { type: "step.finished", payload: { step_id: "a", status: "ok", output: { summary: "Added P-001 Leg" }, duration_ms: 4, error: null } }),
    ]);
    const [running, errored] = screen.getAllByRole("button", { name: /verify_design/ });
    const ordinary = screen.getByRole("button", { name: /add_part/ });
    for (const line of [running!, errored!, ordinary]) expect(line.querySelector(".status--inconclusive, .status--stale")).toBeNull();
    for (const line of [running!, errored!, ordinary]) expect(within(line).queryByText(/^(Pass|Needs repair|Inconclusive|Stale|Not verified)$/)).toBeNull();
    expect(screen.getByRole("alert")).toHaveTextContent("RuntimeError");
    expect(running).toHaveTextContent("running");
  });

  it("[WEB-FRONTEND-101.S1] groups consecutive steps by their recorded phase, in order", async () => {
    await card(fixtures.run.phases.events);
    const headers = Array.from(document.querySelectorAll(".phase__name")).map((n) => n.textContent);
    expect(headers).toEqual(["1 Understand", "2 Design", "3 Verify", "4 Diagnose", "5 Redesign", "6 Verify again"]);
  });

  it("[WEB-FRONTEND-101.S2] steps without a phase fall back to Design and Verify", async () => {
    await card(fixtures.run.success.events);
    expect(Array.from(document.querySelectorAll(".phase__name")).map((n) => n.textContent)).toEqual(["1 Design"]);
    const withCheck = [
      ...twoSteps.slice(0, 3),
      ev(4, 30, { type: "step.started", payload: { step_id: "step-2", kind: "check", name: "verify_design", phase: null, input: {} } }),
      ev(5, 40, { type: "step.finished", payload: { step_id: "step-2", status: "ok", output: {}, duration_ms: 9, error: null } }),
      ev(6, 2500, twoSteps[5]!),
    ].map((e, i) => (i === 5 ? { ...(e as AgentEvent), ...(twoSteps[5] as object), seq: 6 } : e)) as AgentEvent[];
    document.body.innerHTML = "";
    await card(withCheck);
    expect(Array.from(document.querySelectorAll(".phase__name")).map((n) => n.textContent)).toEqual(["1 Design", "2 Verify"]);
  });
});
