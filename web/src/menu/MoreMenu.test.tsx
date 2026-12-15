import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { TopBar } from "../components/TopBar";
import { MoreMenu, type MenuItem } from "./MoreMenu";

const item = (id: string, label: string, onSelect = vi.fn()): MenuItem => ({ id, label, onSelect });
const three = [item("requirements", "Requirements"), item("references", "References"), item("settings", "Settings")];

describe("MoreMenu", () => {
  it("[WEB-FRONTEND-160.S1] lists exactly the supplied items, none disabled", async () => {
    render(<TopBar projectName="Bookcase" revisionNumber={null} menuItems={[item("requirements", "Requirements"), item("settings", "Settings")]} />);
    const button = screen.getByRole("button", { name: "More" });
    expect(button).toHaveAttribute("aria-haspopup", "menu");
    expect(button).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(button);
    const entries = screen.getAllByRole("menuitem");
    expect(entries.map((e) => e.textContent)).toEqual(["Requirements", "Settings"]);
    entries.forEach((e) => expect(e).not.toBeDisabled());
  });

  it("[WEB-FRONTEND-160.S2] selecting an item calls its handler once and closes the menu", async () => {
    const onSelect = vi.fn();
    render(<MoreMenu items={[item("requirements", "Requirements", onSelect), item("settings", "Settings")]} />);
    await userEvent.click(screen.getByRole("button", { name: "More" }));
    await userEvent.click(screen.getByRole("menuitem", { name: "Requirements" }));
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("[WEB-FRONTEND-160.S3] without handlers the top bar has no ⋯ button", () => {
    render(<TopBar projectName="Bookcase" revisionNumber={null} />);
    expect(screen.queryByRole("button", { name: "More" })).toBeNull();
  });

  it("[WEB-FRONTEND-161.S1] ArrowDown moves between items, Esc closes, focuses the button and is not seen by the page", async () => {
    const user = userEvent.setup();
    const pageKey = vi.fn();
    window.addEventListener("keydown", pageKey);
    render(<MoreMenu items={three} />);
    const button = screen.getByRole("button", { name: "More" });
    button.focus();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "Requirements" })).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "References" })).toHaveFocus();
    pageKey.mockClear();
    await user.keyboard("{Escape}");
    window.removeEventListener("keydown", pageKey);
    expect(screen.queryByRole("menu")).toBeNull();
    expect(button).toHaveFocus();
    expect(pageKey).not.toHaveBeenCalled();
  });

  it("[WEB-FRONTEND-161.S2] a press outside closes the menu", async () => {
    render(
      <>
        <MoreMenu items={three} />
        <p>elsewhere</p>
      </>,
    );
    const button = screen.getByRole("button", { name: "More" });
    await userEvent.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    await userEvent.click(screen.getByText("elsewhere"));
    expect(screen.queryByRole("menu")).toBeNull();
    expect(button).toHaveAttribute("aria-expanded", "false");
  });
});
