import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { viewFromEvents } from "../components/Chat/testRunView";
import { sampleRun } from "./testEvents";
import { TraceView } from "./TraceView";

const run = viewFromEvents("run-1", sampleRun());
const view = (over: Partial<Parameters<typeof TraceView>[0]> = {}) => (
  <TraceView run={run} onOpenStep={() => {}} onBack={() => {}} {...over} />
);

describe("TraceView", () => {
  it("[WEB-FRONTEND-172.S1] a step item opens the drawer for that step", async () => {
    const onOpenStep = vi.fn();
    render(view({ onOpenStep }));
    await userEvent.click(screen.getByRole("button", { name: /add_part/ }));
    expect(onOpenStep).toHaveBeenCalledWith(run, run.steps[0], expect.any(HTMLElement));
  });

  it("[WEB-FRONTEND-172.S2] Open in History is offered only when the app supplies the handler", async () => {
    const { rerender } = render(view());
    expect(screen.queryByRole("button", { name: /Open in History/ })).toBeNull();
    const onOpenHistory = vi.fn();
    rerender(view({ onOpenHistory }));
    await userEvent.click(screen.getByRole("button", { name: /Open in History/ }));
    expect(onOpenHistory).toHaveBeenCalledWith(1);
  });

  it("[WEB-FRONTEND-173.S1] the text list matches the model", () => {
    render(view());
    const items = within(screen.getByRole("list", { name: "Trace as a list" })).getAllByRole("listitem");
    expect(items).toHaveLength(5);
    expect(items[0]).toHaveTextContent("You: Request, ok");
    expect(items[2]).toHaveTextContent("Tools: add_part, ok");
    expect(items[3]).toHaveTextContent("Verification gate: verify_design, ok");
    expect(items[4]).toHaveTextContent("Project revisions: Revision #1");
    // lanes: all six are shown, an empty one says so
    expect(screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toEqual(["You", "Agent decisions", "Tools", "Skills", "Verification gate", "Project revisions"]);
    expect(screen.getByText("None in this run")).toBeInTheDocument();
  });
});
