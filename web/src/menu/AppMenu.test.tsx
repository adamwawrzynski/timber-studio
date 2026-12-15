import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { fixtures } from "../api/fixtures";
import { fakeApi, memoryStorage } from "../components/Chat/testApi";
import { createFakeFeed } from "../components/Chat/testHarness";

// The WebGL canvas cannot render in jsdom; the stub exposes the help request it was given.
vi.mock("../viewport/Viewport", () => ({
  Viewport: ({ helpRequest }: { helpRequest?: number }) => <div data-testid="viewport" data-help={helpRequest} />,
}));

const NO_REPORT = { getVerification: async () => ({ revision_number: null, report: null, stale: false }) };

function setup(withRevision: boolean) {
  const api = fakeApi({
    listRuns: vi.fn(async () => []),
    getMessages: vi.fn(async () => []),
    getProject: vi.fn(async () => ({ project: { id: "proj-1", name: "Bookcase", created_at: "2026-12-14T10:00:00Z" }, current_revision: withRevision ? fixtures.revision3Parts : null })),
  });
  render(<App api={api} storage={memoryStorage({})} projectId="proj-1" verificationApi={NO_REPORT} useRunFeed={createFakeFeed().useRunFeed} />);
}

describe("app menu wiring", () => {
  it("lists the available destinations in order and opens one", async () => {
    setup(true);
    await userEvent.click(await screen.findByRole("button", { name: "More" }));
    expect(screen.getAllByRole("menuitem").map((i) => i.textContent)).toEqual(["Compare revisions", "Requirements", "References", "Parts list", "Shortcuts", "Settings"]);
    await userEvent.click(screen.getByRole("menuitem", { name: "Shortcuts" }));
    expect(screen.getByTestId("viewport")).toHaveAttribute("data-help", "1");
    await userEvent.click(screen.getByRole("button", { name: "More" }));
    await userEvent.click(screen.getByRole("menuitem", { name: "Requirements" }));
    expect(await screen.findByRole("button", { name: /back/i })).toBeInTheDocument();
  });

  it("opens History from Compare revisions", async () => {
    setup(true);
    await userEvent.click(await screen.findByRole("button", { name: "More" }));
    await userEvent.click(screen.getByRole("menuitem", { name: "Compare revisions" }));
    expect(await screen.findByRole("button", { name: /back/i })).toBeInTheDocument();
  });

  it("offers Export only when the project has a revision", async () => {
    setup(true);
    expect(await screen.findByRole("button", { name: "Export" })).toBeInTheDocument();
  });

  it("has no Export without a revision", async () => {
    setup(false);
    await screen.findByRole("button", { name: "More" });
    expect(screen.queryByRole("button", { name: "Export" })).toBeNull();
  });
});
