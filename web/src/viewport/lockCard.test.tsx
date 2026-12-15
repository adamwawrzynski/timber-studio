import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { fixtures } from "../api/fixtures";
import { SelectionCard } from "./SelectionCard";

const part = fixtures.revision3Parts.parts[0]!;

describe("selection card lock", () => {
  it("[WEB-FRONTEND-071.S2] offers Lock for an unlocked part and Unlock for a locked one", async () => {
    const onToggle = vi.fn();
    const noop = () => {};
    const { unmount, container } = render(<SelectionCard part={part} onClear={noop} onToggleLock={onToggle} />);
    expect(screen.queryByText("Locked")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Lock" }));
    expect(onToggle).toHaveBeenLastCalledWith(true);
    unmount();

    const locked = render(<SelectionCard part={{ ...part, locked: true }} onClear={noop} onToggleLock={onToggle} />);
    expect(screen.getByText("Locked")).toBeInTheDocument();
    expect(locked.container.querySelector(".selection-card__locked svg")).not.toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Unlock" }));
    expect(onToggle).toHaveBeenLastCalledWith(false);
    expect(container).toBeDefined();
  });
});
