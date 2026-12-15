import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { verificationReport } from "../api/fixtures";
import type { CheckStatus } from "../api/types";
import { ApiError } from "../api/client";
import { answerOf, fakeRevisionsApi, Host, summaries } from "./testSupport";

const six: CheckStatus[] = ["PASS", "FAIL", "WARNING", "NOT_EVALUATED", "INCONCLUSIVE", "STALE"];
const sixReport = () =>
  verificationReport({
    checks: six.map((status, i) => ({ check_id: `check_${i}`, status, required: i < 2, message: `message ${i}`, part_ids: i === 1 ? ["P-002"] : [] })),
  });

const open = async () => {
  await userEvent.click(screen.getByRole("button", { name: /Rev\.03/ }));
  return screen.findByRole("dialog");
};

describe("revision popover", () => {
  it("[WEB-FRONTEND-061.S1] all six statuses are visible with distinct shapes", async () => {
    render(<Host api={fakeRevisionsApi()} verification={answerOf(sixReport())} />);
    const dialog = await open();
    const rows = within(within(dialog).getByRole("list", { name: "Checks" })).getAllByRole("listitem");
    expect(rows).toHaveLength(6);
    const labels = ["Pass", "Fail", "Warning", "Not evaluated", "Inconclusive", "Stale"];
    rows.forEach((row, i) => expect(within(row).getByText(labels[i]!)).toBeInTheDocument());
    const shapes = new Set(rows.map((row) => row.querySelector("svg")?.getAttribute("class")));
    expect(shapes.size).toBe(6);
    expect(within(rows[0]!).getByText("required")).toBeInTheDocument();
    expect(within(rows[2]!).queryByText("required")).not.toBeInTheDocument();
    expect(within(rows[1]!).getByText("P-002")).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-061.S2] revisions newest first with Compare and Restore, history link only with a handler", async () => {
    const first = render(<Host api={fakeRevisionsApi()} verification={answerOf(verificationReport())} />);
    const dialog = await open();
    const list = await within(dialog).findByRole("list", { name: "Revisions" });
    const rows = within(list).getAllByRole("listitem");
    expect(rows.map((r) => within(r).getByText(/^Rev\.0\d$/).textContent)).toEqual(["Rev.03", "Rev.02", "Rev.01"]);
    expect(within(rows[0]!).queryByRole("button")).not.toBeInTheDocument();
    for (const row of rows.slice(1)) {
      expect(within(row).getByRole("button", { name: /Compare/ })).toBeInTheDocument();
      expect(within(row).getByRole("button", { name: /Restore/ })).toBeInTheDocument();
    }
    expect(within(dialog).queryByRole("button", { name: "Open full history" })).not.toBeInTheDocument();
    first.unmount();

    const onOpenHistory = vi.fn();
    render(<Host api={fakeRevisionsApi()} verification={answerOf(verificationReport())} onOpenHistory={onOpenHistory} />);
    await open();
    await userEvent.click(await screen.findByRole("button", { name: "Open full history" }));
    expect(onOpenHistory).toHaveBeenCalledTimes(1);
  });

  it("[WEB-FRONTEND-061.S3] shows loading, and an error with a retry that requests again", async () => {
    let release: (v: typeof summaries) => void = () => {};
    const listRevisions = vi.fn(() => new Promise<typeof summaries>((resolve) => (release = resolve)));
    const pending = render(<Host api={fakeRevisionsApi({ listRevisions })} verification={null} />);
    const dialog = await open();
    expect(within(dialog).getByText("Loading revisions…")).toBeInTheDocument();
    await act(async () => release(summaries));
    pending.unmount();

    const failing = vi.fn().mockRejectedValueOnce(new ApiError(0, "down")).mockResolvedValue(summaries);
    render(<Host api={fakeRevisionsApi({ listRevisions: failing })} verification={null} />);
    const second = await open();
    expect(await within(second).findByText("Could not load the revisions.")).toBeInTheDocument();
    await userEvent.click(within(second).getByRole("button", { name: "Retry" }));
    expect(await within(second).findByRole("list", { name: "Revisions" })).toBeInTheDocument();
    expect(failing).toHaveBeenCalledTimes(2);
  });

  it("[WEB-FRONTEND-062.S1] focus enters, is trapped, and returns to the button on Escape", async () => {
    const user = userEvent.setup();
    render(<Host api={fakeRevisionsApi()} verification={answerOf(verificationReport())} />);
    const button = screen.getByRole("button", { name: /Rev\.03/ });
    button.focus();
    await user.keyboard("{Enter}");
    const dialog = await screen.findByRole("dialog");
    await within(dialog).findByRole("list", { name: "Revisions" });
    expect(dialog.contains(document.activeElement)).toBe(true);
    const focusable = [...dialog.querySelectorAll<HTMLElement>("button:not([disabled])")];
    focusable.at(-1)!.focus();
    await user.tab();
    expect(document.activeElement).toBe(focusable[0]);
    await user.tab({ shift: true });
    expect(document.activeElement).toBe(focusable.at(-1));
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(button).toHaveFocus();
    expect(button).toHaveAttribute("aria-expanded", "false");
  });

  it("[WEB-FRONTEND-062.S2] a press outside closes the popover", async () => {
    render(
      <>
        <Host api={fakeRevisionsApi()} verification={answerOf(verificationReport())} />
        <p>elsewhere</p>
      </>,
    );
    await open();
    await userEvent.click(screen.getByText("elsewhere"));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Rev\.03/ })).toHaveAttribute("aria-expanded", "false");
  });

  it("[WEB-FRONTEND-063.S1] a successful restore changes the current revision", async () => {
    const api = fakeRevisionsApi();
    render(<Host api={api} verification={answerOf(verificationReport())} />);
    const dialog = await open();
    const row = (await within(dialog).findAllByRole("listitem")).find((r) => within(r).queryByText("Rev.01"))!;
    await userEvent.click(within(row).getByRole("button", { name: /Restore/ }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(api.restoreRevision).toHaveBeenCalledTimes(1);
    expect(api.restoreRevision).toHaveBeenCalledWith("p", 1);
    expect(screen.getByRole("button", { name: /Rev\.04/ })).toBeInTheDocument();
    expect(screen.getByText("Restored from Rev.01 as Rev.04")).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-063.S2] a failed restore keeps everything as it was", async () => {
    const api = fakeRevisionsApi({ restoreRevision: vi.fn().mockRejectedValue(new ApiError(409, "a run is already active for this project")) });
    render(<Host api={api} verification={answerOf(verificationReport())} />);
    const dialog = await open();
    const row = (await within(dialog).findAllByRole("listitem")).find((r) => within(r).queryByText("Rev.02"))!;
    await userEvent.click(within(row).getByRole("button", { name: /Restore/ }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("a run is already active for this project");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Rev\.03/ })).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-064.S1] Compare shows counts and the other revision's verdict", async () => {
    const api = fakeRevisionsApi();
    render(<Host api={api} verification={answerOf(verificationReport())} />);
    const dialog = await open();
    const row = (await within(dialog).findAllByRole("listitem")).find((r) => within(r).queryByText("Rev.01"))!;
    const compare = within(row).getByRole("button", { name: /Compare/ });
    await userEvent.click(compare);
    expect(compare).toHaveAttribute("aria-expanded", "true");
    expect(await within(row).findByText("1 added")).toBeInTheDocument();
    expect(within(row).getByText("1 removed")).toBeInTheDocument();
    expect(within(row).getByText("2 modified")).toBeInTheDocument();
    expect(within(row).getByText(/P-009/)).toBeInTheDocument();
    expect(within(row).getByText(/P-002, P-003/)).toBeInTheDocument();
    expect(await within(row).findByText("Needs repair")).toBeInTheDocument();
    expect(api.getRevisionDiff).toHaveBeenCalledWith("p", 1, 3);
    expect(api.getRevisionVerification).toHaveBeenCalledWith("p", 1);
    await userEvent.click(compare);
    expect(compare).toHaveAttribute("aria-expanded", "false");
  });

  it("[WEB-FRONTEND-064.S2] a compare failure is local to its row", async () => {
    const api = fakeRevisionsApi({ getRevisionDiff: vi.fn().mockRejectedValue(new ApiError(500, "boom")) });
    render(<Host api={api} verification={answerOf(verificationReport())} />);
    const dialog = await open();
    const rows = await within(dialog).findAllByRole("listitem");
    const row = rows.find((r) => within(r).queryByText("Rev.01"))!;
    await userEvent.click(within(row).getByRole("button", { name: /Compare/ }));
    expect(await within(row).findByText("Could not compare the revisions.")).toBeInTheDocument();
    expect(within(row).getByRole("button", { name: /Restore/ })).toBeEnabled();
    const other = rows.find((r) => within(r).queryByText("Rev.02"))!;
    expect(within(other).getByRole("button", { name: /Compare/ })).toBeEnabled();
  });
});
