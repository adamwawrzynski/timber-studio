import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { fixtures, verificationReport } from "../api/fixtures";
import type { VerificationAnswer } from "../api/types";
import { PartsPanel } from "./PartsPanel";

const parts = fixtures.revision3Parts.parts; // P-001, P-002, P-003
const noop = () => {};
const props = { parts, selectedId: null, hiddenIds: new Set<string>(), verification: null, onSelect: noop, onToggleHidden: noop, onToggleLock: async () => {}, onClose: noop };
const rows = () => within(screen.getByRole("list", { name: "Parts of the design" })).getAllByRole("listitem");
const selectButton = (i: number) => within(rows()[i]!).getAllByRole("button")[0]!;

describe("parts panel", () => {
  it("[WEB-FRONTEND-070.S1] rows show the parts and stay in sync with the selection", async () => {
    const onSelect = vi.fn();
    const { rerender } = render(<PartsPanel {...props} onSelect={onSelect} />);
    expect(rows()).toHaveLength(3);
    const first = rows()[0]!;
    expect(within(first).getByText(parts[0]!.name)).toBeInTheDocument();
    expect(within(first).getByText(parts[0]!.id)).toBeInTheDocument();
    expect(within(first).getByText(parts[0]!.kind)).toBeInTheDocument();
    expect(within(first).getByText(parts[0]!.material)).toBeInTheDocument();
    await userEvent.click(selectButton(1));
    expect(onSelect).toHaveBeenLastCalledWith(parts[1]!.id);
    rerender(<PartsPanel {...props} onSelect={onSelect} selectedId={parts[2]!.id} />);
    expect(rows()[2]).toHaveAttribute("aria-current", "true");
    expect(rows()[0]).not.toHaveAttribute("aria-current");
  });

  it("[WEB-FRONTEND-070.S2] arrow keys move through the rows as one tab stop", async () => {
    const onSelect = vi.fn();
    render(<PartsPanel {...props} onSelect={onSelect} />);
    selectButton(0).focus();
    await userEvent.keyboard("{ArrowDown}");
    expect(selectButton(1)).toHaveFocus();
    await userEvent.keyboard("{End}");
    expect(selectButton(2)).toHaveFocus();
    await userEvent.keyboard("{ArrowUp}");
    expect(selectButton(1)).toHaveFocus();
    await userEvent.keyboard("{Home}");
    expect(selectButton(0)).toHaveFocus();
    rows().forEach((row, i) =>
      within(row)
        .getAllByRole("button")
        .forEach((b) => expect(b).toHaveAttribute("tabindex", i === 0 ? "0" : "-1")),
    );
    await userEvent.keyboard("{Enter}");
    expect(onSelect).toHaveBeenLastCalledWith(parts[0]!.id);
  });

  it("[WEB-FRONTEND-070.S3] a failing check marks its part; a stale report marks none", () => {
    const report = verificationReport({
      verdict: "REPAIR",
      checks: [{ check_id: "part_interference", status: "FAIL", required: true, message: "overlap", part_ids: [parts[1]!.id] }],
    });
    const fresh: VerificationAnswer = { revision_number: 6, report, stale: false };
    const { rerender } = render(<PartsPanel {...props} verification={fresh} />);
    expect(within(rows()[1]!).getByText("part_interference")).toBeInTheDocument();
    expect(within(rows()[1]!).getByText("Fail")).toBeInTheDocument();
    expect(within(rows()[0]!).getByText("No issues found")).toBeInTheDocument();
    expect(within(rows()[2]!).getByText("No issues found")).toBeInTheDocument();
    const staleReport = { ...report, checks: [{ ...report.checks[0]!, part_ids: [parts[2]!.id] }] };
    rerender(<PartsPanel {...props} verification={{ revision_number: 7, report: staleReport, stale: true }} />);
    expect(screen.getAllByText("No issues found")).toHaveLength(3);
  });
});
