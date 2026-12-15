import { act, render, renderHook, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { RequirementsApi } from "./api";
import { RequirementsButton } from "./RequirementsButton";
import { RequirementsPanel } from "./RequirementsPanel";
import { RequirementsToast } from "./RequirementsToast";
import type { Requirement } from "./types";
import { useRequirements } from "./useRequirements";

const req = (n: number, over: Partial<Requirement> = {}): Requirement => ({
  id: `REQ-00${n}`,
  text: `Requirement text ${n}`,
  priority: "should",
  source: "user",
  status: "confirmed",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  changed_since_revision: false,
  ...over,
});

const three = [
  req(1, { priority: "must", source: "user", status: "confirmed" }),
  req(2, { priority: "should", source: "inferred", status: "proposed" }),
  req(3, { priority: "could", source: "reference", status: "confirmed" }),
];

const spyActions = () => ({ confirm: vi.fn(), remove: vi.fn(), edit: vi.fn() });

describe("requirements web", () => {
  it("[REQUIREMENTS-006.S1] the panel lists requirements with id, text and labelled priority, source and status", () => {
    render(<RequirementsPanel requirements={three} actions={spyActions()} onBack={() => {}} />);
    const rows = within(screen.getByRole("list", { name: "Project requirements" })).getAllByRole("listitem");
    expect(rows).toHaveLength(3);
    expect(rows[0]).toHaveTextContent("REQ-001");
    expect(rows[0]).toHaveTextContent("Requirement text 1");
    for (const label of ["Must", "From you", "Confirmed"]) expect(within(rows[0]!).getByText(label)).toBeInTheDocument();
    for (const label of ["Should", "Inferred by the agent", "Proposed"]) expect(within(rows[1]!).getByText(label)).toBeInTheDocument();
    for (const label of ["Could", "From a reference", "Confirmed"]) expect(within(rows[2]!).getByText(label)).toBeInTheDocument();
    expect(rows[1]!.querySelectorAll("svg").length).toBeGreaterThanOrEqual(3); // icon + label, never colour alone
  });

  it("[REQUIREMENTS-006.S2] Confirm and Remove act on proposed rows only", async () => {
    const actions = spyActions();
    const proposed = [...three, req(4, { status: "proposed", source: "inferred" })];
    render(<RequirementsPanel requirements={proposed} actions={actions} onBack={() => {}} />);
    expect(screen.getAllByRole("button", { name: /^Confirm REQ/ })).toHaveLength(2);
    expect(screen.queryByRole("button", { name: "Confirm REQ-001" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Remove REQ-003" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Confirm REQ-002" }));
    await userEvent.click(screen.getByRole("button", { name: "Remove REQ-004" }));
    expect(actions.confirm).toHaveBeenCalledWith("REQ-002");
    expect(actions.remove).toHaveBeenCalledWith("REQ-004");
  });

  it("[REQUIREMENTS-006.S3] editing saves the new text and the row shows it", async () => {
    let rows = three;
    const list = vi.fn(async () => rows);
    const patch = vi.fn(async (_p: string, id: string, body: { text?: string }) => {
      rows = rows.map((r) => (r.id === id ? { ...r, ...body } : r));
      return rows[0]!;
    });
    const api = { list, patch, confirm: vi.fn(), remove: vi.fn() } as unknown as RequirementsApi;
    function Wired() {
      const r = useRequirements(api, "p1", false);
      return <RequirementsPanel requirements={r.requirements} actions={r.actions} onBack={() => {}} />;
    }
    render(<Wired />);
    await userEvent.click(await screen.findByRole("button", { name: "Edit REQ-001" }));
    const field = screen.getByRole("textbox", { name: "Text of REQ-001" });
    await userEvent.clear(field);
    await userEvent.type(field, "Shelf height 450 mm");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(patch).toHaveBeenCalledWith("p1", "REQ-001", { text: "Shelf height 450 mm" });
    expect(await screen.findByText("Shelf height 450 mm")).toBeInTheDocument();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  });

  it("[REQUIREMENTS-006.S4] Back to chat closes the panel, returns focus to the opener and everything is keyboard reachable", async () => {
    const opener = document.createElement("button");
    document.body.append(opener);
    const onBack = vi.fn();
    render(<RequirementsPanel requirements={three} actions={spyActions()} onBack={onBack} opener={opener} />);
    await userEvent.tab(); // the opener sits before the panel in the tab order
    await userEvent.tab();
    expect(screen.getByRole("button", { name: "Back to chat" })).toHaveFocus();
    await userEvent.tab();
    expect(screen.getByRole("button", { name: "Edit REQ-001" })).toHaveFocus();
    await userEvent.click(screen.getByRole("button", { name: "Back to chat" }));
    expect(onBack).toHaveBeenCalledTimes(1);
    expect(opener).toHaveFocus();
    opener.remove();
  });

  it("[REQUIREMENTS-006.S5] a status message counts preserved and updated requirements after a run", async () => {
    const before = [req(1), req(2), req(3), req(4)];
    const after = [req(1), req(2), req(3), req(4, { text: "Changed by the agent" })];
    const list = vi.fn().mockResolvedValueOnce(before).mockResolvedValue(after);
    const api = { list } as unknown as RequirementsApi;
    const { result, rerender } = renderHook(({ running }) => useRequirements(api, "p1", running), { initialProps: { running: false } });
    await waitFor(() => expect(result.current.requirements).toHaveLength(4));
    rerender({ running: true });
    rerender({ running: false });
    await waitFor(() => expect(result.current.toast).toBe("3 requirements preserved · 1 updated"));
    render(<RequirementsToast message={result.current.toast} />);
    expect(screen.getByRole("status")).toHaveTextContent("3 requirements preserved · 1 updated");
    act(() => result.current.dismissToast());
    expect(result.current.toast).toBeNull();
  });

  it("[REQUIREMENTS-006.S6] top-bar button shows the total and stands out while requirements are unreviewed", async () => {
    const onOpen = vi.fn();
    const { rerender } = render(<RequirementsButton total={3} unreviewed={2} onOpen={onOpen} />);
    const button = screen.getByRole("button", { name: "Requirements, 3 in total, 2 to review" });
    expect(button).toHaveTextContent("3");
    expect(button).toHaveClass("req-button--attention");
    await userEvent.click(button);
    expect(onOpen).toHaveBeenCalledWith(button);
    rerender(<RequirementsButton total={3} unreviewed={0} onOpen={onOpen} />);
    expect(screen.getByRole("button", { name: "Requirements, 3 in total" })).not.toHaveClass("req-button--attention");
    rerender(<RequirementsButton total={0} unreviewed={0} onOpen={onOpen} />);
    expect(screen.getByRole("button", { name: "Requirements" })).toHaveTextContent("");
  });
});
