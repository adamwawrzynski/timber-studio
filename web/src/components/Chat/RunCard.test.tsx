import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { fixtures } from "../../api/fixtures";
import type { AgentEvent } from "../../api/types";
import { RunCard } from "./RunCard";
import { StatusBadge } from "./StatusBadge";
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

const card = (events: AgentEvent[], number = 1) =>
  render(<RunCard run={viewFromEvents("run-1", events)} number={number} onOpenStep={() => {}} />);

describe("run card", () => {
  it("[WEB-FRONTEND-006.S1] shows the header and one line per step in event order", () => {
    card(twoSteps);
    expect(screen.getByRole("heading", { name: "Run #1" })).toBeInTheDocument();
    const header = screen.getByRole("heading", { name: "Run #1" }).parentElement as HTMLElement;
    expect(within(header).getByText("completed")).toBeInTheDocument();
    expect(within(header).getByText("2.5 s")).toBeInTheDocument();
    const lines = screen.getAllByRole("button", { name: /add_part/ });
    expect(lines).toHaveLength(2);
    expect(lines[0]).toHaveTextContent("Added P-001 Leg");
    expect(lines[0]).toHaveTextContent("7 ms");
    expect(lines[0]).toHaveTextContent("ok");
    expect(lines[0]?.querySelector("svg")).not.toBeNull();
    expect(lines[1]).toHaveTextContent("Added P-002 Top");
  });

  it("[WEB-FRONTEND-006.S2] error steps stay expanded as alerts and running steps show a spinner", () => {
    card([
      ...fixtures.run.errorStep.events.slice(0, 3),
      ev(10, 500, { type: "step.started", payload: { step_id: "step-2", kind: "tool", name: "add_part", phase: null, input: {} } }),
    ]);
    expect(screen.getByRole("alert")).toHaveTextContent("part P-999 not found");
    const running = screen.getAllByRole("button", { name: /add_part/ })[0] as HTMLElement;
    expect(running).toHaveTextContent("running");
    expect(running.querySelector("svg")).not.toBeNull();
    expect(running.closest("[aria-live='polite']")).not.toBeNull();
  });

  it("[WEB-FRONTEND-006.S3] a revision.created event appears as a saved line after its step", () => {
    card(fixtures.run.success.events);
    const line = screen.getByText("Rev.03 saved");
    const step = screen.getByRole("button", { name: /add_part/ });
    expect(step.compareDocumentPosition(line) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});

describe("status badge", () => {
  it("[WEB-FRONTEND-015.S2] every status has a shape icon and a distinct text label", () => {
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
});
