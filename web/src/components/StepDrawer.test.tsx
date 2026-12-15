import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { fixtures, verificationReport, verifyStep } from "../api/fixtures";
import type { CheckView } from "../api/types";
import { StepDrawer } from "./StepDrawer";
import { fakeApi, memoryStorage } from "./Chat/testApi";
import { createFakeFeed, expandRuns, Harness } from "./Chat/testHarness";

async function openDrawer() {
  const api = fakeApi({ listRuns: vi.fn(async () => [fixtures.runs[0]!]), getMessages: vi.fn(async () => fixtures.messages.slice(0, 1)) });
  const storage = memoryStorage();
  render(<Harness api={api} storage={storage} openId={fixtures.project.id} useRunFeed={createFakeFeed().useRunFeed} />);
  const user = userEvent.setup();
  await expandRuns();
  const line = await screen.findByRole("button", { name: /add_part/ });
  await user.click(line);
  return { user, line };
}

describe("step drawer", () => {
  it("[WEB-FRONTEND-007.S1] shows input, output, status, duration and the raw events", async () => {
    const { user } = await openDrawer();
    const dialog = await screen.findByRole("dialog", { name: "Step details" });
    expect(within(dialog).getByText(/"Shelf"/)).toBeInTheDocument(); // input JSON
    expect(within(dialog).getByText(/"part_id": "P-003"/)).toBeInTheDocument(); // output JSON
    expect(within(dialog).getByText("ok")).toBeInTheDocument();
    expect(within(dialog).getByText("12 ms")).toBeInTheDocument();
    await user.click(within(dialog).getByRole("tab", { name: "Raw" }));
    expect(within(dialog).getByText(/"type": "step.started"/)).toBeInTheDocument();
    expect(within(dialog).getByText(/"type": "step.finished"/)).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-007.S2] Escape closes the drawer and returns focus to the step line", async () => {
    const { user, line } = await openDrawer();
    await screen.findByRole("dialog", { name: "Step details" });
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(line).toHaveFocus();
  });

  const checks: CheckView[] = [
    { check_id: "schema_validity", status: "PASS", required: true, message: "All parts are valid.", part_ids: [] },
    { check_id: "geometry_validity", status: "PASS", required: true, message: "All solids are valid.", part_ids: [] },
    { check_id: "part_interference", status: "FAIL", required: true, message: "Parts overlap by 1200 mm3.", part_ids: ["P-004", "P-002"] },
    { check_id: "external_dimensions", status: "NOT_EVALUATED", required: false, message: "No target dimensions.", part_ids: [] },
  ];

  it("[WEB-FRONTEND-033.S1] checks are listed in report order with status, required marker, message and parts", () => {
    const report = verificationReport({ verdict: "REPAIR", revision_number: 5, summary: "REPAIR - part_interference: overlap", checks });
    const step = verifyStep({ output: report as unknown as Record<string, unknown> });
    render(<StepDrawer step={step} events={[]} trigger={null} onClose={() => {}} />);
    const dialog = screen.getByRole("dialog", { name: "Step details" });
    const items = within(dialog).getAllByRole("listitem");
    expect(items.map((li) => within(li).getByText(/_/).textContent)).toEqual(checks.map((c) => c.check_id));
    expect(within(items[0]!).getByText("Pass")).toBeInTheDocument();
    expect(items[0]!.querySelector("svg")).not.toBeNull();
    expect(within(items[2]!).getByText("Fail")).toBeInTheDocument();
    expect(within(items[3]!).getByText("Not evaluated")).toBeInTheDocument();
    expect(items.map((li) => within(li).queryByText("required") !== null)).toEqual([true, true, true, false]);
    expect(within(items[2]!).getByText("Parts overlap by 1200 mm3.")).toBeInTheDocument();
    expect(items[2]).toHaveTextContent("P-004");
    expect(items[2]).toHaveTextContent("P-002");
    expect(within(dialog).getByText("Rev.05")).toBeInTheDocument();
    expect(within(dialog).getAllByText("Needs repair").length).toBeGreaterThan(0);
    expect(within(dialog).getByText("Input")).toBeInTheDocument();
    expect(within(dialog).getByText("Output")).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-033.S2] other steps keep the old drawer", () => {
    const step = verifyStep({ kind: "tool", name: "add_part", input: { name: "Shelf" }, output: { part_id: "P-003" } });
    render(<StepDrawer step={step} events={[]} trigger={null} onClose={() => {}} />);
    const dialog = screen.getByRole("dialog", { name: "Step details" });
    expect(within(dialog).queryByText("Checks")).toBeNull();
    expect(within(dialog).queryByText("Needs repair")).toBeNull();
    expect(within(dialog).queryByText("Pass")).toBeNull();
    expect(within(dialog).getByText(/"Shelf"/)).toBeInTheDocument();
    expect(within(dialog).getByText(/"part_id": "P-003"/)).toBeInTheDocument();
  });
});
