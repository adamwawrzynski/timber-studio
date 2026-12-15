import ReactThreeTestRenderer from "@react-three/test-renderer";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { type ComponentProps, useRef, useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fixtures } from "../api/fixtures";
import { focusCamera } from "./cameraMath";
import { PartsScene } from "./PartsScene";
import { type RigApi } from "./CameraRig";
import { Viewport } from "./Viewport";

vi.mock("@react-three/fiber", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@react-three/fiber")>()),
  Canvas: () => <div data-testid="canvas" />,
}));

const parts = fixtures.revision3Parts.parts;
const noop = () => {};
const fakeRig = () => ({ fit: vi.fn(), focus: vi.fn(), view: vi.fn(), zoom: vi.fn(), orbit: vi.fn(), pan: vi.fn() }) satisfies RigApi;

function Harness({ rig, ...props }: Partial<Omit<ComponentProps<typeof Viewport>, "rig">> & { rig: RigApi }) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const ref = useRef<RigApi | null>(rig);
  return (
    <>
      <textarea aria-label="composer" />
      <Viewport parts={parts} selectedId={selectedId} onSelect={setSelectedId} onClear={() => setSelectedId(null)} revisionError={false} {...props} rig={ref} />
    </>
  );
}

beforeEach(() => localStorage.clear());

describe("viewport tools", () => {
  it("[WEB-FRONTEND-120.S1] the toolbar toggles one tool at a time and Fit is an action", async () => {
    const rig = fakeRig();
    render(<Harness rig={rig} />);
    const toolbar = screen.getByRole("toolbar", { name: "Viewport tools" });
    const names = Array.from(toolbar.querySelectorAll("button")).map((b) => b.getAttribute("aria-label"));
    expect(names).toEqual(["Select", "Orbit", "Pan", "Fit", "Measure"]);
    expect(screen.getByRole("button", { name: "Select" })).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: "Pan" }));
    expect(screen.getByRole("button", { name: "Pan" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Select" })).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(screen.getByRole("button", { name: "Fit" }));
    expect(rig.fit).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Fit" })).not.toHaveAttribute("aria-pressed");
  });

  it("[WEB-FRONTEND-121.S1] view buttons and zoom ask the camera rig", async () => {
    const rig = fakeRig();
    render(<Harness rig={rig} />);
    await userEvent.click(screen.getByRole("button", { name: "Top view" }));
    expect(rig.view).toHaveBeenCalledWith("top", expect.any(Array));
    await userEvent.click(screen.getByRole("button", { name: "Zoom in" }));
    expect(rig.zoom).toHaveBeenLastCalledWith(0.8);
    await userEvent.click(screen.getByRole("button", { name: "Zoom out" }));
    expect(rig.zoom).toHaveBeenLastCalledWith(1.25);
  });

  it("[WEB-FRONTEND-121.S2] the appearance toggle switches the scene to wireframe", async () => {
    render(<Harness rig={fakeRig()} />);
    const toggle = screen.getByRole("button", { name: "Wireframe" });
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-pressed", "true");
    const renderer = await ReactThreeTestRenderer.create(<PartsScene parts={parts} selectedId={null} onSelect={noop} onClear={noop} wireframe />);
    const materials = renderer.scene.findAllByType("Mesh").map((m) => (m.instance as unknown as { material: { wireframe: boolean } }).material);
    expect(materials.every((m) => m.wireframe)).toBe(true);
  });

  it("[WEB-FRONTEND-121.S3] the parts-list toggle appears only with a handler", async () => {
    const onToggle = vi.fn();
    const { rerender } = render(<Viewport parts={parts} selectedId={null} onSelect={noop} onClear={noop} revisionError={false} />);
    expect(screen.queryByRole("button", { name: "Parts list" })).toBeNull();
    rerender(<Viewport parts={parts} selectedId={null} onSelect={noop} onClear={noop} revisionError={false} onTogglePartsList={onToggle} />);
    await userEvent.click(screen.getByRole("button", { name: "Parts list" }));
    expect(onToggle).toHaveBeenCalledTimes(1);
  });

  it("[WEB-FRONTEND-122.S3] the explode slider steps under reduced motion and announces its value", () => {
    render(<Harness rig={fakeRig()} />);
    const slider = screen.getByRole("slider", { name: "Assembled / Exploded" });
    expect(slider).toHaveAttribute("step", "0.01");
    expect(slider).toHaveAttribute("aria-valuetext", "Assembled");
    fireEvent.change(slider, { target: { value: "0.5" } });
    expect(slider).toHaveAttribute("aria-valuetext", "Exploded 50%");
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: true, media: query, addEventListener: noop, removeEventListener: noop }));
    render(<Harness rig={fakeRig()} />);
    expect(screen.getAllByRole("slider", { name: "Assembled / Exploded" })[1]).toHaveAttribute("step", "0.25");
    vi.unstubAllGlobals();
  });

  it("[WEB-FRONTEND-123.S1] Isolate shows only the selected part until toggled off", async () => {
    render(<Harness rig={fakeRig()} selectedId="P-002" />);
    const isolate = screen.getByRole("button", { name: "Isolate" });
    await userEvent.click(isolate);
    expect(isolate).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("status")).toHaveTextContent("Only P-002 is shown");
    const only = await ReactThreeTestRenderer.create(<PartsScene parts={parts} selectedId={null} onSelect={noop} onClear={noop} hiddenIds={new Set(["P-001", "P-003"])} />);
    expect(only.scene.findAllByType("Mesh").map((m) => m.instance.name)).toEqual(["P-002"]);
    await userEvent.click(isolate);
    expect(isolate).toHaveAttribute("aria-pressed", "false");
    expect(screen.queryByText("Only P-002 is shown")).toBeNull();
  });

  it("[WEB-FRONTEND-123.S2] Lock is a slot filled only when the app supplies a handler", async () => {
    const { rerender } = render(<Viewport parts={parts} selectedId="P-002" onSelect={noop} onClear={noop} revisionError={false} />);
    expect(screen.queryByRole("button", { name: /Lock/ })).toBeNull();
    const onToggleLock = vi.fn();
    rerender(<Viewport parts={parts} selectedId="P-002" onSelect={noop} onClear={noop} revisionError={false} onToggleLock={onToggleLock} />);
    await userEvent.click(screen.getByRole("button", { name: "Lock" }));
    expect(onToggleLock).toHaveBeenLastCalledWith("P-002", true);
    const lockedParts = parts.map((p) => (p.id === "P-002" ? { ...p, locked: true } : p));
    rerender(<Viewport parts={lockedParts} selectedId="P-002" onSelect={noop} onClear={noop} revisionError={false} onToggleLock={onToggleLock} />);
    await userEvent.click(screen.getByRole("button", { name: "Unlock" }));
    expect(onToggleLock).toHaveBeenLastCalledWith("P-002", false);
  });

  it("[WEB-FRONTEND-124.S1] the hint names the four gestures", () => {
    render(<Harness rig={fakeRig()} />);
    expect(screen.getByText(/double-click a part to focus/)).toHaveTextContent("Drag to orbit · right-drag to pan · scroll to zoom · double-click a part to focus");
  });

  it("[WEB-FRONTEND-124.S2] double-click on a part reports its id, and a part's focus target is its centre", async () => {
    const onFocusPart = vi.fn();
    const renderer = await ReactThreeTestRenderer.create(<PartsScene parts={parts} selectedId={null} onSelect={noop} onClear={noop} onFocusPart={onFocusPart} />);
    await renderer.fireEvent(renderer.scene.findByProps({ name: "P-002" }), "doubleClick");
    expect(onFocusPart).toHaveBeenCalledWith("P-002");
    const p2 = parts.find((p) => p.id === "P-002")!;
    expect(focusCamera(p2, 45).target).toEqual(p2.position_mm.map((v) => v / 1000));
  });

  it("[WEB-FRONTEND-125.S2] letter shortcuts are ignored while a text field has focus", async () => {
    const rig = fakeRig();
    render(<Harness rig={rig} />);
    screen.getByLabelText("composer").focus();
    await userEvent.keyboard("f");
    expect(rig.fit).not.toHaveBeenCalled();
    (document.activeElement as HTMLElement).blur();
    await userEvent.keyboard("f");
    expect(rig.fit).toHaveBeenCalledTimes(1);
  });

  it("[WEB-FRONTEND-125.S3] the help overlay lists shortcuts and can switch them off, persistently", async () => {
    const rig = fakeRig();
    render(<Harness rig={rig} />);
    await userEvent.keyboard("?");
    const dialog = screen.getByRole("dialog", { name: "Keyboard shortcuts" });
    expect(dialog).toHaveTextContent("Frame the selection");
    await userEvent.click(screen.getByRole("checkbox", { name: "Enable keyboard shortcuts" }));
    expect(localStorage.getItem("timber.shortcuts")).toBe("off");
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    await userEvent.keyboard("f");
    expect(rig.fit).not.toHaveBeenCalled();
    await userEvent.keyboard("?");
    expect(screen.getByRole("dialog", { name: "Keyboard shortcuts" })).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-125.S4] arrows, plus/minus and Tab drive the focused viewport", async () => {
    const rig = fakeRig();
    const { container } = render(<Harness rig={rig} />);
    const region = container.querySelector<HTMLElement>(".viewport")!;
    region.focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(rig.orbit).toHaveBeenCalledWith(expect.any(Number), 0);
    expect(rig.orbit.mock.calls[0]![0]).not.toBe(0);
    await userEvent.keyboard("{Shift>}{ArrowLeft}{/Shift}");
    expect(rig.pan).toHaveBeenCalledTimes(1);
    expect(rig.pan.mock.calls[0]![0]).toBeLessThan(0);
    await userEvent.keyboard("+");
    expect(rig.zoom).toHaveBeenLastCalledWith(0.8);
    await userEvent.keyboard("{Tab}");
    expect(screen.getByText("P-001", { selector: "code" })).toBeInTheDocument();
    region.focus();
    await userEvent.keyboard("{Tab}");
    expect(screen.getByText("P-002", { selector: "code" })).toBeInTheDocument();
  });
});
