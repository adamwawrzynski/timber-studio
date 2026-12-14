import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { setCatalog } from "../i18n/t";
import { CheckStatusBadge, VerdictPill } from "./VerdictPill";

afterEach(() => setCatalog({}));

const pillOf = (text: string) => screen.getByText(text).closest(".status") as HTMLElement;

describe("verdict pill", () => {
  it("[WEB-FRONTEND-031.S1] each verdict has its own shape and label", () => {
    render(
      <>
        <VerdictPill verdict="PASS" />
        <VerdictPill verdict="REPAIR" />
        <VerdictPill verdict="INCONCLUSIVE" />
      </>,
    );
    const pills = ["Pass", "Needs repair", "Inconclusive"].map(pillOf);
    for (const pill of pills) expect(pill.querySelector("svg")).not.toBeNull();
    expect(new Set(pills.map((p) => p.className)).size).toBe(3);
  });

  it("[WEB-FRONTEND-031.S2] the stale and not-verified variants", () => {
    render(
      <>
        <VerdictPill verdict="stale" revision={4} />
        <VerdictPill verdict="none" />
      </>,
    );
    const stale = pillOf("Stale");
    expect(stale.querySelector("svg")).not.toBeNull();
    expect(stale.querySelector("s")).toHaveTextContent("Rev.04");
    const none = pillOf("Not verified");
    expect(none.querySelector("svg")).not.toBeNull();
    expect(stale.className).not.toContain("status--pass");
    expect(none.className).not.toContain("status--pass");
  });

  it("[WEB-FRONTEND-035.S1] pills are never colour-only and use the catalog", () => {
    const all = () => (
      <>
        <VerdictPill verdict="PASS" />
        <VerdictPill verdict="REPAIR" />
        <VerdictPill verdict="INCONCLUSIVE" />
        <VerdictPill verdict="stale" revision={4} />
        <VerdictPill verdict="none" />
        <CheckStatusBadge status="WARNING" />
      </>
    );
    const { container, unmount } = render(all());
    const check = () => {
      const pills = container.querySelectorAll(".status");
      expect(pills).toHaveLength(6);
      for (const pill of pills) {
        expect(pill.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
        expect(pill.textContent?.trim()).not.toBe("");
      }
    };
    check();
    expect(screen.getByText("Pass")).toBeInTheDocument();
    expect(screen.getByText("out of date")).toBeInTheDocument(); // stale pill carries the hint for assistive tech
    unmount();
    setCatalog({ "verdict.PASS": "Zaliczone", "verdict.stale": "Nieaktualne" });
    render(all());
    expect(screen.getByText("Zaliczone")).toBeInTheDocument();
    expect(screen.getByText("Nieaktualne")).toBeInTheDocument();
  });
});
