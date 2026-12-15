import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { fixtures } from "../api/fixtures";
import { LockSuggestion } from "./LockSuggestion";
import { suggestLocks } from "./suggestLocks";

const parts = [10, 11, 12].map((n) => ({ ...fixtures.revision3Parts.parts[0]!, id: `P-0${n}`, locked: n === 11 }));

describe("lock suggestion", () => {
  it("[WEB-FRONTEND-072.S1] detects the keep phrase and the mentioned unlocked parts", () => {
    expect(suggestLocks("move the top shelf up, keep @P-010 and @P-011 where they are", parts)).toEqual(["P-010"]);
    expect(suggestLocks("move @P-010 up", parts)).toEqual([]);
    expect(suggestLocks("keep the legs", parts)).toEqual([]);
  });

  it("[WEB-FRONTEND-072.S2] Lock locks every named part, No only dismisses", async () => {
    const onLock = vi.fn(async () => {});
    const onDismiss = vi.fn();
    const first = render(<LockSuggestion ids={["P-010", "P-012"]} onLock={onLock} onDismiss={onDismiss} />);
    expect(screen.getByText("Lock P-010, P-012?")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Lock" }));
    expect(onLock).toHaveBeenCalledWith(["P-010", "P-012"]);
    first.unmount();

    const again = vi.fn(async () => {});
    render(<LockSuggestion ids={["P-010"]} onLock={again} onDismiss={onDismiss} />);
    await userEvent.click(screen.getByRole("button", { name: "No" }));
    expect(onDismiss).toHaveBeenCalledTimes(1);
    expect(again).not.toHaveBeenCalled();
  });
});
