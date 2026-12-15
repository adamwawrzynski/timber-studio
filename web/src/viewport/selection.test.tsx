import ReactThreeTestRenderer from "@react-three/test-renderer";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { Mesh, MeshStandardMaterial } from "three";
import { fixtures } from "../api/fixtures";
import { PartsScene } from "./PartsScene";
import { pruneSelection } from "./pruneSelection";
import { Viewport } from "./Viewport";

vi.mock("@react-three/fiber", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@react-three/fiber")>()),
  Canvas: () => <div data-testid="canvas" />,
}));

const parts = fixtures.revision3Parts.parts;

describe("selection", () => {
  it("[WEB-FRONTEND-010.S1] click selects, clicking away or Escape clears, the card shows the part details", async () => {
    const onSelect = vi.fn();
    const onClear = vi.fn();
    const renderer = await ReactThreeTestRenderer.create(
      <PartsScene parts={parts} selectedId={null} onSelect={onSelect} onClear={onClear} />,
    );
    await renderer.fireEvent(renderer.scene.findByProps({ name: "P-002" }), "click");
    expect(onSelect).toHaveBeenCalledWith("P-002");
    await renderer.fireEvent(renderer.scene.children[0]!, "pointerMissed");
    expect(onClear).toHaveBeenCalledTimes(1);

    const viewportClear = vi.fn();
    const props = { parts, onSelect, onClear: viewportClear, revisionError: false };
    const { rerender } = render(<Viewport {...props} selectedId="P-002" />);
    expect(screen.getByText("Right leg")).toBeInTheDocument();
    expect(screen.getByText("P-002")).toBeInTheDocument();
    expect(screen.getByText("oak")).toBeInTheDocument();
    expect(screen.getByText("40 × 1000 × 40 mm")).toBeInTheDocument();

    await userEvent.keyboard("{Escape}");
    expect(viewportClear).toHaveBeenCalledTimes(1);

    rerender(<Viewport {...props} selectedId={null} />);
    expect(screen.queryByText("P-002")).not.toBeInTheDocument();
  });

  it("the selection card's Ask about this button calls onAsk", async () => {
    const onAsk = vi.fn();
    const noop = () => {};
    render(<Viewport parts={parts} selectedId="P-002" onSelect={noop} onClear={noop} onAsk={onAsk} revisionError={false} />);
    await userEvent.click(screen.getByRole("button", { name: "Ask about this" }));
    expect(onAsk).toHaveBeenCalledTimes(1);
  });

  it("outlines only the selected part", async () => {
    const noop = () => {};
    const renderer = await ReactThreeTestRenderer.create(
      <PartsScene parts={parts} selectedId="P-003" onSelect={noop} onClear={noop} />,
    );
    const outlined = renderer.scene.findAllByType("Mesh").filter((m) => m.allChildren.some((c) => c.type === "LineSegments2"));
    expect(outlined.map((m) => m.props.name)).toEqual(["P-003"]);
  });

  it("[WEB-FRONTEND-010.S3] a selection whose part is missing from the new revision is cleared", () => {
    expect(pruneSelection(parts, "P-002")).toBe("P-002");
    expect(pruneSelection(parts.filter((p) => p.id !== "P-002"), "P-002")).toBeNull();
    expect(pruneSelection(parts, null)).toBeNull();
  });
});

describe("opacity", () => {
  it("the Opacity slider makes the model see-through", () => {
    render(<Viewport parts={parts} selectedId={null} onSelect={() => {}} onClear={() => {}} revisionError={false} />);
    fireEvent.change(screen.getByRole("slider", { name: "Opacity" }), { target: { value: "0.4" } });
    expect(screen.getByRole("slider", { name: "Opacity" })).toHaveValue("0.4");
  });

  it("PartsScene draws transparent, depth-write-free materials below full opacity", async () => {
    const renderer = await ReactThreeTestRenderer.create(<PartsScene parts={parts} selectedId={null} onSelect={() => {}} onClear={() => {}} opacity={0.4} />);
    const material = (renderer.scene.findByProps({ name: "P-002" }).instance as unknown as Mesh).material as MeshStandardMaterial;
    expect([material.transparent, material.opacity, material.depthWrite]).toEqual([true, 0.4, false]);
  });
});
