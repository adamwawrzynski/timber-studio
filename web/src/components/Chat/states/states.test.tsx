import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import type { Config } from "../../../api/types";
import { BudgetCallout } from "./BudgetCallout";
import { ConnectionLostCallout } from "./ConnectionLostCallout";
import { NoKeyCallout } from "./NoKeyCallout";
import { ReconnectingBanner } from "./ReconnectingBanner";
import { composerDisabled } from "./config";

const noKey: Config = { provider: "anthropic", has_key: false };

describe("no-key state", () => {
  it("[WEB-FRONTEND-011.S1] shows an in-chat callout and disables the composer when the key is missing", () => {
    render(<NoKeyCallout config={noKey} />);
    expect(screen.getByText("Live design needs a model key.")).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(composerDisabled(noKey)).toBe(true);
  });

  it("[WEB-FRONTEND-011.S2] shows no callout and keeps the composer enabled when a key is present", () => {
    for (const config of [
      { provider: "scripted", has_key: true },
      { provider: "anthropic", has_key: true },
    ] satisfies Config[]) {
      const { container, unmount } = render(<NoKeyCallout config={config} />);
      expect(container).toBeEmptyDOMElement();
      expect(composerDisabled(config)).toBe(false);
      unmount();
    }
  });
});

describe("connection-lost state", () => {
  it("[WEB-FRONTEND-012.S1] announces the reconnect attempt in a polite live region", () => {
    render(<ReconnectingBanner streamStatus={{ state: "reconnecting", attempt: 1 }} />);
    const live = screen.getByText("Reconnecting…").closest("[aria-live]");
    expect(live).toHaveAttribute("aria-live", "polite");
    expect(live).toHaveTextContent("Attempt 1 of 5");
  });

  it("[WEB-FRONTEND-012.S2] offers Retry now and Stay offline once attempts are exhausted", async () => {
    const onRetry = vi.fn();
    const onStayOffline = vi.fn();
    render(<ConnectionLostCallout streamStatus={{ state: "lost" }} onRetry={onRetry} onStayOffline={onStayOffline} />);
    expect(screen.getByText("Connection lost.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Retry now" }));
    await userEvent.click(screen.getByRole("button", { name: "Stay offline" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
    expect(onStayOffline).toHaveBeenCalledTimes(1);
  });
});

describe("budget-reached state", () => {
  it("[WEB-FRONTEND-013.S1] states iterations and the saved revision, and Stop here dismisses it", async () => {
    const onContinue = vi.fn();
    function Harness() {
      const [open, setOpen] = useState(true);
      return open ? <BudgetCallout iterations={8} revisionNumber={7} onStopHere={() => setOpen(false)} onContinue={onContinue} /> : null;
    }
    render(<Harness />);
    expect(screen.getByText("Budget reached.")).toBeInTheDocument();
    expect(screen.getByText(/8 iterations/)).toHaveTextContent("Rev.07");
    await userEvent.click(screen.getByRole("button", { name: "Continue with more budget" }));
    expect(onContinue).toHaveBeenCalledOnce();
    await userEvent.click(screen.getByRole("button", { name: "Stop here" }));
    expect(screen.queryByText("Budget reached.")).toBeNull();
  });
});
