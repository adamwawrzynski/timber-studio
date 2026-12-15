import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { verificationReport } from "../api/fixtures";
import { diff, summaries } from "../revisions/testSupport";
import { HistoryPanel, type HistoryApi } from "./HistoryPanel";
import { fakeHistoryApi } from "./testSupport";

function panel(api: HistoryApi, over: Partial<Parameters<typeof HistoryPanel>[0]> = {}) {
  return render(<HistoryPanel api={api} projectId="p" currentNumber={3} onBack={() => {}} onRestored={() => {}} onOverlay={() => {}} {...over} />);
}

const rows = async () => within(await screen.findByRole("list", { name: "Revisions" })).getAllByRole("listitem");

describe("History panel", () => {
  it("[WEB-FRONTEND-151.S1] rows carry verdict and summary, newest first", async () => {
    const api = fakeHistoryApi({
      listRevisions: vi.fn(async () => summaries.map((s) => (s.number === 3 ? { ...s, run_id: "run-9" } : s))),
      getRevisionVerification: vi.fn(async (_p: string, n: number) => ({
        revision_number: n,
        report: n === 1 ? null : verificationReport({ revision_number: n, verdict: n === 2 ? "REPAIR" : "PASS" }),
        stale: false,
      })),
    });
    const onOpenRun = vi.fn();
    panel(api, { onOpenRun });
    const list = await rows();
    expect(list.map((r) => within(r).getByText(/^Rev\.0\d$/).textContent)).toEqual(["Rev.03", "Rev.02", "Rev.01"]);
    list.forEach((r, i) => expect(within(r).getByText(`Summary ${3 - i}`)).toBeInTheDocument());
    expect(await within(list[1]!).findByText("Needs repair")).toBeInTheDocument();
    expect(await within(list[0]!).findByText("Pass")).toBeInTheDocument();
    expect(await within(list[2]!).findByText("Not verified")).toBeInTheDocument();
    await userEvent.click(within(list[0]!).getByRole("button", { name: "Open trace of Rev.03" }));
    expect(onOpenRun).toHaveBeenCalledWith("run-9");
    expect(within(list[1]!).queryByRole("button", { name: /trace/ })).not.toBeInTheDocument();
  });

  it("[WEB-FRONTEND-152.S1] choosing A and B loads the diff and shows the card", async () => {
    const api = fakeHistoryApi();
    panel(api);
    const list = await rows();
    const [r3, r2, r1] = list;
    expect(within(r2!).getByRole("button", { name: /Set as A/ })).toHaveAttribute("aria-pressed", "true"); // default A: previous revision
    expect(within(r3!).getByRole("button", { name: /Set as B/ })).toHaveAttribute("aria-pressed", "true"); // default B: current
    await userEvent.click(within(r1!).getByRole("button", { name: /Set as A/ }));
    expect(within(r1!).getByRole("button", { name: /Set as A/ })).toHaveAttribute("aria-pressed", "true");
    expect(await screen.findByRole("heading", { name: "What changed" })).toBeInTheDocument();
    expect(api.getRevisionDiff.mock.calls.filter(([, a, b]) => a === 1 && b === 3)).toHaveLength(1);
    expect(api.getRevisionDiff).toHaveBeenCalledWith("p", 1, 3);
  });

  it("[WEB-FRONTEND-152.S2] the same revision as A and B needs no request", async () => {
    const api = fakeHistoryApi();
    panel(api);
    const [, r2] = await rows();
    await userEvent.click(within(r2!).getByRole("button", { name: /Set as B/ }));
    expect(screen.getByText("Nothing to compare")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "What changed" })).not.toBeInTheDocument();
    expect(api.getRevisionDiff.mock.calls.filter(([, a, b]) => a === b)).toHaveLength(0);
  });

  it("[WEB-FRONTEND-154.S1] the card states counts, ids with fields, B's verdict and preserved requirements", async () => {
    panel(fakeHistoryApi({ getRevisionDiff: vi.fn(async () => ({ ...diff, requirements_preserved: 3 })) }));
    const card = within(await screen.findByRole("region", { name: "What changed" }));
    expect(card.getByText("1 added")).toBeInTheDocument();
    expect(card.getByText("1 removed")).toBeInTheDocument();
    expect(card.getByText("2 modified")).toBeInTheDocument();
    for (const text of ["P-009", "P-001", "P-002 (position_mm)", "P-003 (size_mm)"]) expect(card.getByText(text)).toBeInTheDocument();
    expect(await card.findByText("Needs repair")).toBeInTheDocument(); // the default fake report of Rev.03 (B)
    expect(card.getByText("3 requirements preserved")).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-154.S2] an unknown requirements count is omitted", async () => {
    panel(fakeHistoryApi()); // the fake diff has requirements_preserved: null
    const card = within(await screen.findByRole("region", { name: "What changed" }));
    expect(card.getByText("1 added")).toBeInTheDocument();
    expect(screen.queryByText(/requirements preserved/)).not.toBeInTheDocument();
  });
});
