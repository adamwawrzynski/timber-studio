import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { Chat } from "./Chat/Chat";
import { TopBar } from "./TopBar";

const noop = () => {};
const feed = () => {
  throw new Error("no runs in the shell test");
};

function Shell() {
  return (
    <>
      <TopBar projectName="Plant stand" revisionNumber={6} />
      <Chat
        transcript={[]}
        useRunFeed={feed}
        onReportRun={noop}
        onOpenStep={noop}
        composer={{ onSend: async () => true, onStop: noop, sending: false, running: false, alert: null }}
      />
      <main>
        <div data-testid="viewport-stub" />
      </main>
    </>
  );
}

describe("app shell", () => {
  it("[WEB-FRONTEND-001.S1] exposes a banner, the Design chat region and a main region with the viewport", () => {
    render(<Shell />);
    expect(screen.getAllByRole("banner")).toHaveLength(1);
    expect(screen.getAllByRole("region")).toHaveLength(1);
    expect(screen.getByRole("region", { name: "Design chat" })).toBeInTheDocument();
    const main = screen.getByRole("main");
    expect(within(main).getByTestId("viewport-stub")).toBeInTheDocument();
    expect(screen.getByText("Agentic")).toBeInTheDocument();
    expect(screen.getByText("Rev.06")).toBeInTheDocument();
    expect(screen.getByText("Plant stand")).toBeInTheDocument();
    // layout CSS uses the tokens; the tokens carry the contract values
    const layout = readFileSync("src/App.css", "utf8");
    expect(layout).toContain("var(--topbar-height)");
    expect(layout).toContain("var(--chat-width)");
    const tokens = readFileSync("src/styles/tokens.css", "utf8");
    expect(tokens).toMatch(/--topbar-height:\s*56px/);
    expect(tokens).toMatch(/--chat-width:\s*440px/);
  });

  it("[WEB-FRONTEND-001.S2] Design tab is selected, Assembly and Analysis are aria-disabled and inert", async () => {
    const user = userEvent.setup();
    render(<Shell />);
    expect(screen.getByRole("tab", { name: "Design" })).toHaveAttribute("aria-selected", "true");
    const assembly = screen.getByRole("tab", { name: /Assembly/ });
    const analysis = screen.getByRole("tab", { name: /Analysis/ });
    expect(assembly).toHaveAttribute("aria-disabled", "true");
    expect(analysis).toHaveAttribute("aria-disabled", "true");
    await user.click(assembly);
    expect(screen.getByRole("tab", { name: "Design" })).toHaveAttribute("aria-selected", "true");
    expect(assembly).toHaveAttribute("aria-selected", "false");
  });
});
