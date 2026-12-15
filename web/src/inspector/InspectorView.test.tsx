import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { AgentEvent } from "../api/types";
import { viewFromEvents } from "../components/Chat/testRunView";
import { ev, sampleRun, step, usage } from "../trace/testEvents";
import { InspectorView } from "./InspectorView";

const view = (events: AgentEvent[]) => render(<InspectorView run={viewFromEvents("run-1", events)} onBack={() => {}} />);
const started = ev(1, { type: "run.started", payload: { user_message_id: "m1", provider: "scripted", model: "s" } });
const finished = (seq: number) => ev(seq, { type: "run.finished", payload: { status: "completed", error: null, usage } });

describe("InspectorView", () => {
  it("[WEB-FRONTEND-180.S1] selecting a step shows its input and output as mono text", async () => {
    view(sampleRun());
    await userEvent.click(screen.getByRole("button", { name: /add_part/ }));
    const detail = screen.getByRole("region", { name: "Event detail" });
    const [input, output] = within(detail).getAllByText(/P-001/, { selector: "pre" });
    expect(input).toHaveTextContent('"part_id": "P-001"');
    expect(output).toHaveTextContent('"summary": "Added P-001"');
  });

  it("[WEB-FRONTEND-180.S2] large JSON collapses behind Show more and Copy ID copies the step id", async () => {
    const user = userEvent.setup();
    view([started, ...step(2, "step-9", "tool", "big", { output: { rows: Array.from({ length: 60 }, (_, i) => i) } }), finished(4)]);
    await user.click(screen.getByRole("button", { name: /big/ }));
    const output = () => within(screen.getByRole("region", { name: "Event detail" })).getAllByText(/"rows"/, { selector: "pre" })[0]!;
    expect(output().textContent!.split("\n").length).toBe(40);
    await user.click(screen.getByRole("button", { name: "Show more" }));
    expect(output().textContent!.split("\n").length).toBe(64);
    await user.click(screen.getByRole("button", { name: "Copy ID" }));
    expect(await navigator.clipboard.readText()).toBe("step-9");
  });

  it("[WEB-FRONTEND-181.S1] the Errors filter lists only the failed step and announces the count", async () => {
    view([started, ...step(2, "s1", "tool", "fine"), ...step(4, "s2", "tool", "broken", { status: "error", error: "boom" }), finished(6)]);
    await userEvent.click(screen.getByRole("button", { name: "Errors" }));
    expect(screen.getByRole("button", { name: "Errors" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "All" })).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("button", { name: /broken/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /fine/ })).toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent("1 event");
  });

  it("[WEB-FRONTEND-182.S1] shows the totals from run.finished and per-step latency", () => {
    view([started, ...step(2, "s1", "tool", "slow", { ms: 250 }), finished(4)]);
    const totals = screen.getByRole("region", { name: "Cost and tokens" });
    expect(totals).toHaveTextContent("1200");
    expect(totals).toHaveTextContent("340");
    expect(screen.getByText("250 ms")).toBeInTheDocument();
    cleanup();
    view([started, ...step(2, "s1", "tool", "slow")]); // no run.finished yet
    expect(screen.getByText("Run still in progress")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Cost and tokens" })).toBeNull();
  });
});
