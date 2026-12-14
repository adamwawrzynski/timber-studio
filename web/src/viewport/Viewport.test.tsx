import { render, screen } from "@testing-library/react";
import ReactThreeTestRenderer from "@react-three/test-renderer";
import { describe, expect, it, vi } from "vitest";
import { fixtures } from "../api/fixtures";
import { PartsScene } from "./PartsScene";
import { Viewport } from "./Viewport";

// jsdom has no WebGL: the real Canvas is replaced by an inert element (scene content is tested through test-renderer).
vi.mock("@react-three/fiber", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@react-three/fiber")>()),
  Canvas: () => <div data-testid="canvas" />,
}));

const parts = fixtures.revision3Parts.parts;
const noop = () => {};

describe("Viewport", () => {
  it("[WEB-FRONTEND-009.S2] scene holds one mesh per part and an empty list shows the empty state", async () => {
    const renderer = await ReactThreeTestRenderer.create(
      <PartsScene parts={parts} selectedId={null} onSelect={noop} onClear={noop} />,
    );
    expect(renderer.scene.findAllByType("Mesh")).toHaveLength(3);

    const { rerender } = render(
      <Viewport parts={parts} selectedId={null} onSelect={noop} onClear={noop} revisionError={false} />,
    );
    expect(screen.queryByText("Your model will appear here as the agent works.")).not.toBeInTheDocument();
    expect(screen.getByRole("img", { name: "3D view with 3 parts" })).toBeInTheDocument();

    rerender(<Viewport parts={[]} selectedId={null} onSelect={noop} onClear={noop} revisionError={false} />);
    expect(screen.getByText("Your model will appear here as the agent works.")).toBeInTheDocument();
  });
});
