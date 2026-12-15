import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App, { type ActionsApi } from "../App";
import { ApiError } from "../api/client";
import { fixtures } from "../api/fixtures";
import { fakeApi, memoryStorage } from "../components/Chat/testApi";
import { createFakeFeed } from "../components/Chat/testHarness";
import { PROJECT_KEY } from "../state/useProject";
import { fakeRevisionsApi } from "../revisions/testSupport";

// The WebGL canvas cannot render in jsdom; the stub exposes the parts it was given.
vi.mock("../viewport/Viewport", () => ({
  Viewport: ({ parts, onTogglePartsList }: { parts: { id: string }[]; onTogglePartsList?: () => void }) => (
    <div data-testid="viewport" data-parts={parts.map((p) => p.id).join(",")}>
      <button type="button" onClick={onTogglePartsList}>
        Parts list
      </button>
    </div>
  ),
}));

function setup(lockPart: ActionsApi["lockPart"]) {
  const actionsApi: ActionsApi = { ...fakeRevisionsApi(), getRevision: vi.fn(async () => fixtures.revision3Parts), lockPart, answerQuestion: vi.fn(async () => ({})) };
  render(
    <App
      api={fakeApi()}
      actionsApi={actionsApi}
      verificationApi={{ getVerification: async () => ({ revision_number: 3, report: null, stale: false }) }}
      storage={memoryStorage({ [PROJECT_KEY]: fixtures.project.id })}
      projectId={fixtures.project.id}
      useRunFeed={createFakeFeed().useRunFeed}
    />,
  );
  return actionsApi;
}

const openPanel = async () => {
  await userEvent.click(await screen.findByRole("button", { name: "Parts list" }));
  return screen.getByRole("complementary", { name: "Parts" });
};
const first = fixtures.revision3Parts.parts[0]!;
const second = fixtures.revision3Parts.parts[1]!;

describe("parts panel in the app", () => {
  it("[WEB-FRONTEND-070.S4] hiding a part removes it from the viewport without changing the revision", async () => {
    setup(vi.fn());
    const panel = await openPanel();
    const toggle = within(panel).getByRole("button", { name: `Hide ${first.name}` });
    await userEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("viewport")).toHaveAttribute("data-parts", fixtures.revision3Parts.parts.slice(1).map((p) => p.id).join(","));
    expect(within(panel).getAllByRole("listitem")).toHaveLength(3);
    expect(screen.getByRole("button", { name: /Rev\.03/ })).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("complementary", { name: "Parts" })).not.toBeInTheDocument();
  });

  it("[WEB-FRONTEND-070.S5] the lock toggle uses the endpoint and surfaces failures", async () => {
    const lockedRevision = { ...fixtures.revision3Parts, number: 4, parts: fixtures.revision3Parts.parts.map((p) => (p.id === second.id ? { ...p, locked: true } : p)) };
    const lockPart = vi.fn().mockResolvedValueOnce(lockedRevision).mockRejectedValueOnce(new ApiError(409, "a run is already active for this project"));
    setup(lockPart);
    const panel = await openPanel();
    const toggle = within(panel).getByRole("button", { name: `Lock ${second.name}` });
    await userEvent.click(toggle);
    expect(lockPart).toHaveBeenCalledWith(fixtures.project.id, second.id, true);
    expect(await within(panel).findByRole("button", { name: `Lock ${second.name}`, pressed: true })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Rev\.04/ })).toBeInTheDocument();

    const other = within(panel).getByRole("button", { name: `Lock ${first.name}` });
    await userEvent.click(other);
    expect(await within(panel).findByRole("alert")).toHaveTextContent("a run is already active for this project");
    expect(other).toHaveAttribute("aria-pressed", "false");
  });
});
