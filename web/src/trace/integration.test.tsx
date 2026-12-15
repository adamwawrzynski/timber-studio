import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { fixtures } from "../api/fixtures";
import { fakeApi, memoryStorage } from "../components/Chat/testApi";
import { createFakeFeed, expandRuns } from "../components/Chat/testHarness";
import { PROJECT_KEY } from "../state/useProject";

vi.mock("../viewport/Viewport", () => ({ Viewport: () => <div data-testid="viewport" /> }));

describe("Trace and Inspector in the app", () => {
  it("[WEB-FRONTEND-174.S1] the run-card link opens the Trace of that run and Back returns to the chat", async () => {
    const user = userEvent.setup();
    render(<App api={fakeApi()} storage={memoryStorage({ [PROJECT_KEY]: fixtures.project.id })} projectId={fixtures.project.id} useRunFeed={createFakeFeed().useRunFeed} verificationApi={{ getVerification: async () => ({ revision_number: 3, report: null, stale: false }) }} />);
    await expandRuns();
    const links = await screen.findAllByRole("button", { name: "View trace" });
    await user.click(links[1]!); // run 2: failed, no steps
    expect(screen.getByRole("heading", { level: 2, name: "Trace" })).toBeInTheDocument();
    const trace = within(screen.getByRole("region", { name: "Trace" }));
    expect(trace.queryByRole("button", { name: /add_part/ })).toBeNull(); // run 1's step is not here
    expect(trace.getAllByText("None in this run")).toHaveLength(5);
    await user.click(screen.getByRole("button", { name: "Back to chat" }));
    expect(screen.queryByRole("heading", { name: "Trace" })).toBeNull();
    expect(links[1]).toHaveFocus();

    // the drawer shortcuts of a step open the Inspector / Trace of its run, replacing any open panel
    await user.click(screen.getAllByRole("button", { name: /add_part/ })[0]!);
    const drawer = screen.getByRole("dialog");
    await user.click(within(drawer).getByRole("button", { name: "Run Inspector" }));
    expect(screen.getByRole("heading", { level: 2, name: "Run Inspector" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Event detail" })).toHaveTextContent("add_part");
  });
});
