import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { fixtures } from "./api/fixtures";
import { createFakeFeed } from "./components/Chat/testHarness";
import { fakeApi, memoryStorage } from "./components/Chat/testApi";
import { PROJECT_KEY } from "./state/useProject";

// The WebGL canvas cannot render in jsdom; the stub exposes the parts it was given and lets a test select one.
vi.mock("./viewport/Viewport", () => ({
  Viewport: ({ parts, onSelect }: { parts: { id: string; name: string }[]; onSelect: (id: string) => void }) => (
    <div data-testid="viewport" data-parts={parts.map((p) => p.id).join(",")}>
      {parts.map((p) => (
        <button key={p.id} type="button" onClick={() => onSelect(p.id)}>
          Select {p.name}
        </button>
      ))}
    </div>
  ),
}));

function setup(over: Parameters<typeof fakeApi>[0] = {}) {
  const api = fakeApi(over);
  render(<App api={api} storage={memoryStorage({ [PROJECT_KEY]: fixtures.project.id })} useRunFeed={createFakeFeed().useRunFeed} />);
  return api;
}

describe("App", () => {
  it("renders the stored run card, the answer and the current revision's parts", async () => {
    setup({ getRun: vi.fn(async () => fixtures.run.errorStep) });
    await screen.findAllByRole("article");
    await waitFor(() => expect(screen.getByTestId("viewport")).toHaveAttribute("data-parts", "P-001,P-002,P-003"));
    expect(screen.getByRole("region", { name: "Design chat" })).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-015.S1] gives every button, tab and textbox an accessible name and defines the focus ring", async () => {
    setup({ getRun: vi.fn(async () => fixtures.run.errorStep) });
    await screen.findAllByRole("article");
    const controls = [...screen.getAllByRole("button"), ...screen.getAllByRole("tab"), ...screen.getAllByRole("textbox")];
    expect(controls.length).toBeGreaterThan(3);
    controls.forEach((el) => expect(el).toHaveAccessibleName());
    const css = readFileSync("src/styles/base.css", "utf8");
    expect(css).toMatch(/:focus-visible\s*{[^}]*outline:\s*2px solid var\(--primary\)[^}]*outline-offset:\s*2px/);
  });

  it("[WEB-FRONTEND-010.S2] sends the selected part as @id context and shows the chip", async () => {
    const api = setup();
    await userEvent.click(await screen.findByRole("button", { name: "Select Shelf" }));
    expect(screen.getByText("@P-003 Shelf")).toBeInTheDocument();
    await userEvent.type(screen.getByRole("textbox", { name: "Message" }), "make it thicker");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(api.startRun).toHaveBeenCalledWith(fixtures.project.id, "@P-003 make it thicker"));
  });

  it("disables sending and shows the no-key callout when the server has no key", async () => {
    setup({ getConfig: vi.fn(async () => fixtures.config.anthropicNoKey) });
    await screen.findAllByRole("status");
    expect(within(screen.getByRole("region", { name: "Design chat" })).getByRole("button", { name: "Send" })).toBeDisabled();
  });
});
