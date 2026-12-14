import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { fixtures } from "../api/fixtures";
import { fakeApi, memoryStorage } from "./Chat/testApi";
import { createFakeFeed, Harness } from "./Chat/testHarness";

async function openDrawer() {
  const api = fakeApi({ listRuns: vi.fn(async () => [fixtures.runs[0]!]), getMessages: vi.fn(async () => fixtures.messages.slice(0, 1)) });
  const storage = memoryStorage({ "timber.projectId": fixtures.project.id });
  render(<Harness api={api} storage={storage} useRunFeed={createFakeFeed().useRunFeed} />);
  const user = userEvent.setup();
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
});
