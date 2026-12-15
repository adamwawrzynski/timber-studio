import { render, screen } from "@testing-library/react";
import ReactThreeTestRenderer from "@react-three/test-renderer";
import type { Mesh } from "three";
import { describe, expect, it, vi } from "vitest";
import { fixtures } from "../api/fixtures";
import type { AgentEvent } from "../api/types";
import { viewFromEvents } from "../components/Chat/testRunView";
import { PartsScene } from "../viewport/PartsScene";
import { Viewport } from "../viewport/Viewport";
import { ghostsFor, PreviewScene } from "../viewport/PreviewScene";
import { AskCard, previewOfRun } from "./AskCard";

// jsdom has no WebGL: the real Canvas is replaced by an inert element (scene content is tested through test-renderer).
vi.mock("@react-three/fiber", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@react-three/fiber")>()),
  Canvas: () => <div data-testid="canvas" />,
}));

const ev = (seq: number, e: Pick<AgentEvent, "type" | "payload">): AgentEvent => ({ seq, run_id: "run-1", project_id: "p", ts: "2026-12-14T10:00:00Z", ...e }) as AgentEvent;
const ghost = (name: string, x: number) => ({ name, kind: "box", size_mm: [600, 18, 300], position_mm: [x, 100, 0], material: "oak", color: "#c9a66b" });
const input = { question: "Like this?", options: ["Yes"], preview: [ghost("Top", 0), ghost("Leg", 100), { ...ghost("Bad", 0), size_mm: [0, 1, 1] }] };
const started = ev(1, { type: "step.started", payload: { step_id: "s1", kind: "tool", name: "ask_user", phase: null, input } });
const finished = ev(2, { type: "step.finished", payload: { step_id: "s1", status: "ok", output: { answer: "Yes" }, duration_ms: 3, error: null } });
const api = { answerQuestion: vi.fn() };
const noop = () => {};
const model = fixtures.revision3Parts.parts[0]!;

describe("question preview", () => {
  it("[WEB-FRONTEND-081.S1] the preview is shown as ghosts next to the model while the question is open", async () => {
    const run = viewFromEvents("run-1", [started]);
    const preview = previewOfRun(run);
    expect(preview.map((p) => p.name)).toEqual(["Top", "Leg"]); // the invalid part is dropped
    render(<AskCard run={run} api={api} />);
    expect(screen.getByText("A preview is shown in the model.")).toBeInTheDocument();

    const renderer = await ReactThreeTestRenderer.create(
      <>
        <PartsScene parts={[model]} selectedId={null} onSelect={noop} onClear={noop} />
        <PreviewScene parts={preview} />
      </>,
    );
    const meshes = renderer.scene.findAllByType("Mesh");
    expect(meshes).toHaveLength(3);
    const opacity = (m: (typeof meshes)[number]) => ((m.instance as Mesh).material as { opacity: number }).opacity;
    expect(meshes.filter((m) => opacity(m) < 1)).toHaveLength(2);
    expect(meshes.filter((m) => m.allChildren.some((c) => c.type === "LineSegments2"))).toHaveLength(2);
  });

  it("[WEB-FRONTEND-081.S2] the preview disappears with the question", async () => {
    const run = viewFromEvents("run-1", [started, finished]);
    expect(previewOfRun(run)).toEqual([]);
    render(<AskCard run={run} api={api} />);
    expect(screen.queryByText("A preview is shown in the model.")).not.toBeInTheDocument();
    const renderer = await ReactThreeTestRenderer.create(<PartsScene parts={[model]} selectedId={null} onSelect={noop} onClear={noop} />);
    expect(renderer.scene.findAllByType("Mesh")).toHaveLength(1);
  });

  it("[WEB-FRONTEND-081.S3] an empty model still shows the ghost, a diff overlay hides it", async () => {
    const preview = previewOfRun(viewFromEvents("run-1", [started]));
    render(<Viewport parts={[]} preview={preview} selectedId={null} onSelect={noop} onClear={noop} revisionError={false} />);
    expect(screen.queryByText("Your model will appear here as the agent works.")).not.toBeInTheDocument();
    const renderer = await ReactThreeTestRenderer.create(<PreviewScene parts={ghostsFor(preview, null)} />);
    expect(renderer.scene.findAllByType("Mesh")).toHaveLength(2);
    expect(ghostsFor(preview, [{ part: model, status: "unchanged", outline: "none", colorToken: null }])).toEqual([]);
  });
});
