import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { verificationReport } from "../api/fixtures";
import type { CheckView } from "../api/types";
import { TopBar } from "../components/TopBar";
import { answerOf } from "./testSupport";

const check = (id: string, status: CheckView["status"], required = true): CheckView => ({ check_id: id, status, required, message: "m", part_ids: [] });

describe("revision button", () => {
  it("[WEB-FRONTEND-060.S1] a verified design reads '3 of 4 checks' in one button", () => {
    const report = verificationReport({
      verdict: "REPAIR",
      checks: [check("a", "PASS"), check("b", "PASS"), check("c", "PASS"), check("d", "FAIL"), check("e", "NOT_EVALUATED", false)],
    });
    render(<TopBar projectName="Plant stand" revisionNumber={6} verification={answerOf(report)} />);
    const button = screen.getByRole("button", { name: /Rev\.06/ });
    expect(within(button).getByText("Rev.06")).toBeInTheDocument();
    expect(within(button).getByText("Needs repair")).toBeInTheDocument();
    expect(within(button).getByText("3 of 4 checks")).toBeInTheDocument();
    expect(button.querySelector("svg")).not.toBeNull();
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveAttribute("aria-haspopup", "dialog");
  });

  it("[WEB-FRONTEND-060.S2] stale and unverified states have no count", () => {
    const stale = render(<TopBar projectName="P" revisionNumber={6} verification={answerOf(verificationReport({ revision_number: 5 }), true)} />);
    const button = screen.getByRole("button", { name: /Rev\.06/ });
    expect(within(button).getByText("Stale")).toBeInTheDocument();
    expect(button.querySelector("s")).toHaveTextContent("Rev.05");
    expect(button).not.toHaveTextContent("checks");
    stale.unmount();
    render(<TopBar projectName="P" revisionNumber={6} verification={answerOf(null)} />);
    const none = screen.getByRole("button", { name: /Rev\.06/ });
    expect(within(none).getByText("Not verified")).toBeInTheDocument();
    expect(none).not.toHaveTextContent("checks");
  });
});
