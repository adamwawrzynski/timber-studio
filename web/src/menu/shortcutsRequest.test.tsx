import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { fixtures } from "../api/fixtures";
import { Viewport } from "../viewport/Viewport";

vi.mock("@react-three/fiber", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@react-three/fiber")>()),
  Canvas: () => <div data-testid="canvas" />,
}));

// The menu's "Shortcuts" item asks the viewport to open its existing help overlay.
describe("Viewport help request", () => {
  it("opens the shortcuts overlay each time the request counter changes", () => {
    const props = { parts: fixtures.revision3Parts.parts, selectedId: null, onSelect: () => {}, onClear: () => {}, revisionError: false };
    const { rerender } = render(<Viewport {...props} helpRequest={0} />);
    expect(screen.queryByRole("dialog")).toBeNull();
    rerender(<Viewport {...props} helpRequest={1} />);
    expect(screen.getByRole("dialog", { name: "Keyboard shortcuts" })).toBeInTheDocument();
  });
});
