import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "./../App";
import { fixtures } from "../api/fixtures";
import { createFakeFeed } from "../components/Chat/testHarness";
import { fakeApi, memoryStorage } from "../components/Chat/testApi";
import { PROJECT_KEY } from "../state/useProject";
import { ApiError } from "../api/client";
import { restored, summaries } from "../revisions/testSupport";
import { fakeHistoryApi } from "./testSupport";

// The WebGL canvas cannot render in jsdom; the stub reports the overlay it was given.
vi.mock("../viewport/Viewport", () => ({
  Viewport: ({ diffOverlay }: { diffOverlay?: { part: { id: string }; outline: string }[] | null }) => (
    <div data-testid="viewport" data-overlay={diffOverlay ? diffOverlay.map((o) => `${o.part.id}:${o.outline}`).join(",") : "none"} />
  ),
}));

function setup(actions = fakeHistoryApi()) {
  const { container } = render(
    <App
      api={fakeApi()}
      actionsApi={actions as never}
      verificationApi={{ getVerification: async () => ({ revision_number: 3, report: null, stale: false }) }}
      storage={memoryStorage({ [PROJECT_KEY]: fixtures.project.id })}
      projectId={fixtures.project.id}
      useRunFeed={createFakeFeed().useRunFeed}
    />,
  );
  return { actions, workspace: container.querySelector(".workspace")! };
}

const topbar = () => within(document.querySelector<HTMLElement>(".topbar")!);
const openHistory = async () => {
  await userEvent.click(await screen.findByRole("button", { name: /Rev\.03/ }));
  await userEvent.click(await screen.findByRole("button", { name: "Open full history" }));
};

describe("History panel in the app", () => {
  it("[WEB-FRONTEND-150.S1] opens in place of the chat with the viewport live, and Back returns to the chat", async () => {
    const { workspace } = setup();
    await openHistory();
    expect(await screen.findByRole("heading", { name: "History" })).toBeInTheDocument();
    expect(workspace).toHaveClass("workspace--panel");
    expect(screen.getByTestId("viewport")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Back to chat" }));
    expect(screen.queryByRole("heading", { name: "History" })).not.toBeInTheDocument();
    expect(workspace).not.toHaveClass("workspace--panel");
    expect(topbar().getByRole("button", { name: /Rev\.03/ })).toHaveFocus();
  });

  it("[WEB-FRONTEND-155.S1] Restore adopts the new revision and the list shows a new top row", async () => {
    const listRevisions = vi.fn().mockResolvedValueOnce(summaries).mockResolvedValueOnce(summaries).mockResolvedValue([...summaries, { ...summaries[2]!, id: "r4", number: 4, summary: restored.summary }]);
    const { actions } = setup(fakeHistoryApi({ listRevisions }));
    await openHistory();
    const rows = within(await screen.findByRole("list", { name: "Revisions" })).getAllByRole("listitem");
    await userEvent.click(within(rows[2]!).getByRole("button", { name: /^Restore/ }));
    expect(actions.restoreRevision).toHaveBeenCalledTimes(1);
    expect(actions.restoreRevision).toHaveBeenCalledWith(fixtures.project.id, 1);
    expect(await screen.findByRole("status", { name: "Restore result" })).toHaveTextContent("Restored from Rev.01 as Rev.04");
    expect(topbar().getByRole("button", { name: /Rev\.04/ })).toBeInTheDocument(); // the top bar follows the adopted revision
    const after = within(screen.getByRole("list", { name: "Revisions" })).getAllByRole("listitem");
    expect(after).toHaveLength(4);
    expect(within(after[0]!).getByText("Rev.04")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "History" })).toBeInTheDocument(); // the panel stays open
  });

  it("[WEB-FRONTEND-155.S2] a failed restore shows the backend text and keeps the current revision", async () => {
    const restoreRevision = vi.fn().mockRejectedValue(new ApiError(409, "a run is already active for this project"));
    setup(fakeHistoryApi({ restoreRevision }));
    await openHistory();
    const rows = within(await screen.findByRole("list", { name: "Revisions" })).getAllByRole("listitem");
    await userEvent.click(within(rows[2]!).getByRole("button", { name: /^Restore/ }));
    expect(await within(screen.getByRole("region", { name: "History" })).findByRole("alert")).toHaveTextContent("a run is already active for this project");
    expect(topbar().getByRole("button", { name: /Rev\.03/ })).toBeInTheDocument();
    expect(topbar().queryByRole("button", { name: /Rev\.04/ })).not.toBeInTheDocument();
    expect(within(rows[2]!).getByRole("button", { name: /^Restore/ })).toBeEnabled();
  });

  it("[WEB-FRONTEND-153.S2] the viewport gets the overlay while the panel has a diff, and none once it is closed", async () => {
    setup();
    await openHistory();
    expect(screen.getByTestId("viewport")).toHaveAttribute("data-overlay", "none");
    await waitFor(() => expect(screen.getByTestId("viewport").getAttribute("data-overlay")).toContain("P-002:dotted"));
    await userEvent.click(screen.getByRole("button", { name: "Back to chat" }));
    expect(screen.getByTestId("viewport")).toHaveAttribute("data-overlay", "none");
  });
});
