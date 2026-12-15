import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { describe, expect, it, vi } from "vitest";
import { verificationReport } from "../api/fixtures";
import { useVerification, type VerificationApi } from "../verification/useVerification";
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

  it("[WEB-FRONTEND-001.S2] Design is selected, Assembly is selectable, Analysis is aria-disabled and inert", async () => {
    const user = userEvent.setup();
    render(<Shell />);
    expect(screen.getByRole("tab", { name: "Design" })).toHaveAttribute("aria-selected", "true");
    const assembly = screen.getByRole("tab", { name: /Assembly/ });
    const analysis = screen.getByRole("tab", { name: /Analysis/ });
    expect(assembly).not.toHaveAttribute("aria-disabled", "true");
    expect(analysis).toHaveAttribute("aria-disabled", "true");
    await user.click(analysis);
    expect(screen.getByRole("tab", { name: "Design" })).toHaveAttribute("aria-selected", "true");
    expect(analysis).toHaveAttribute("aria-selected", "false");
  });

  describe("verification chip", () => {
    function Bar({ api, rev }: { api: VerificationApi; rev: number | null }) {
      const verification = useVerification(api, "project-1", rev, 0);
      return <TopBar projectName="Plant stand" revisionNumber={rev} verification={verification} />;
    }

    it("[WEB-FRONTEND-034.S1] a current report shows its verdict in the revision button inside a status region", async () => {
      const getVerification = vi.fn(async () => ({ revision_number: 6, report: verificationReport(), stale: false }));
      render(<Bar api={{ getVerification }} rev={6} />);
      const status = await screen.findByRole("status");
      expect(await within(status).findByText("Pass")).toBeInTheDocument();
      expect(screen.getByText("Rev.06")).toBeInTheDocument();
      expect(within(status).getByText("Rev.06")).toBeInTheDocument(); // the revision button sits inside the polite status region
    });

    it("[WEB-FRONTEND-034.S3] no report shows Not verified; no revision shows no chip and asks nothing", async () => {
      const getVerification = vi.fn(async () => ({ revision_number: 6, report: null, stale: false }));
      const first = render(<Bar api={{ getVerification }} rev={6} />);
      expect(await screen.findByText("Not verified")).toBeInTheDocument();
      first.unmount();
      getVerification.mockClear();
      render(<Bar api={{ getVerification }} rev={null} />);
      expect(screen.queryByRole("status")).not.toBeInTheDocument();
      expect(getVerification).not.toHaveBeenCalled();
    });
  });
});
