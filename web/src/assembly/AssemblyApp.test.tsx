import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import App, { type ActionsApi } from "../App";
import { fixtures } from "../api/fixtures";
import type { Assembly, AssemblyStep } from "../api/types";
import { fakeApi, memoryStorage } from "../components/Chat/testApi";
import { createFakeFeed } from "../components/Chat/testHarness";
import { fakeRevisionsApi } from "../revisions/testSupport";
import { PROJECT_KEY } from "../state/useProject";

// The WebGL canvas cannot render in jsdom; the stub exposes what the app hands the viewport.
vi.mock("../viewport/Viewport", () => ({
  Viewport: ({ parts, alsoHidden, extraOffsetsMm }: { parts: { id: string }[]; alsoHidden?: ReadonlySet<string>; extraOffsetsMm?: object }) => (
    <div data-testid="viewport" data-parts={parts.map((p) => p.id).join(",")} data-hidden={[...(alsoHidden ?? [])].join(",")} data-offsets={JSON.stringify(extraOffsetsMm ?? null)} />
  ),
}));

const step = (index: number, part_id: string, over: Partial<AssemblyStep> = {}): AssemblyStep => ({
  index,
  part_id,
  direction: index === 0 ? null : [0, -1, 0],
  travel_mm: index === 0 ? null : 1000,
  status: "clear",
  reason: null,
  blocked_by: null,
  samples: index === 0 ? null : 11,
  joint_ids: [],
  tools: [],
  ...over,
});
const plan = (...steps: AssemblyStep[]): Assembly => ({ revision_number: 3, steps });
const THREE = plan(step(0, "P-001"), step(1, "P-002"), step(2, "P-003"));

function setup(getAssembly: (p: string, n: number) => Promise<Assembly>) {
  const actionsApi: ActionsApi = { ...fakeRevisionsApi(), getRevision: vi.fn(async () => fixtures.revision3Parts), lockPart: vi.fn(), answerQuestion: vi.fn(async () => ({})) };
  render(
    <App
      api={fakeApi()}
      actionsApi={actionsApi}
      assemblyApi={{ getAssembly }}
      verificationApi={{ getVerification: async () => ({ revision_number: 3, report: null, stale: false }) }}
      storage={memoryStorage({ [PROJECT_KEY]: fixtures.project.id })}
      projectId={fixtures.project.id}
      useRunFeed={createFakeFeed().useRunFeed}
    />,
  );
}
const openAssembly = async () => userEvent.click(await screen.findByRole("tab", { name: "Assembly" }));
const dock = () => screen.getByRole("region", { name: "Assembly" });
const stubMotion = (reduce: boolean) =>
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: reduce, media: query, addEventListener: vi.fn(), removeEventListener: vi.fn() }));

afterEach(() => vi.unstubAllGlobals());

describe("Assembly tab in the app", () => {
  it("[WEB-FRONTEND-190.S1] the tab shows and hides the dock", async () => {
    const getAssembly = vi.fn(async () => THREE);
    setup(getAssembly);
    await screen.findByTestId("viewport");
    expect(screen.queryByRole("region", { name: "Assembly" })).not.toBeInTheDocument();
    expect(getAssembly).not.toHaveBeenCalled();
    await openAssembly();
    expect(screen.getByRole("tab", { name: "Assembly" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Design" })).toHaveAttribute("aria-selected", "false");
    expect(await screen.findByText("Step 1 of 3")).toBeInTheDocument();
    expect(getAssembly).toHaveBeenCalledWith(fixtures.project.id, 3);
    await userEvent.click(screen.getByRole("tab", { name: "Design" }));
    expect(screen.queryByRole("region", { name: "Assembly" })).not.toBeInTheDocument();
  });

  it("[WEB-FRONTEND-190.S2] a failed load shows an alert and keeps all parts", async () => {
    setup(vi.fn(async () => Promise.reject(new Error("boom"))));
    await openAssembly();
    expect(await within(await screen.findByRole("region", { name: "Assembly" })).findByRole("alert")).toHaveTextContent("Could not plan the assembly");
    expect(screen.getByTestId("viewport")).toHaveAttribute("data-hidden", "");
    expect(screen.getByTestId("viewport")).toHaveAttribute("data-parts", "P-001,P-002,P-003");
  });

  it("[WEB-FRONTEND-191.S1] Next and Previous change what is visible", async () => {
    stubMotion(true);
    setup(vi.fn(async () => THREE));
    await openAssembly();
    await screen.findByText("Step 1 of 3");
    expect(screen.getByRole("button", { name: "Previous step" })).toBeDisabled();
    expect(screen.getByTestId("viewport")).toHaveAttribute("data-hidden", "P-002,P-003");
    await userEvent.click(screen.getByRole("button", { name: "Next step" }));
    expect(screen.getByText("Step 2 of 3")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous step" })).toBeEnabled();
    expect(screen.getByTestId("viewport")).toHaveAttribute("data-hidden", "P-003");
  });

  it("[WEB-FRONTEND-191.S2] reduced motion jumps: no slide offset", async () => {
    stubMotion(true);
    setup(vi.fn(async () => THREE));
    await openAssembly();
    await screen.findByText("Step 1 of 3");
    await userEvent.click(screen.getByRole("button", { name: "Next step" }));
    expect(JSON.parse(screen.getByTestId("viewport").dataset.offsets!)).toEqual({});
  });

  it("[WEB-FRONTEND-191.S3] the moving part starts back along its direction and ends in place", async () => {
    stubMotion(false);
    const frames: FrameRequestCallback[] = [];
    vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => frames.push(cb));
    vi.stubGlobal("cancelAnimationFrame", () => {});
    setup(vi.fn(async () => THREE));
    await openAssembly();
    await screen.findByText("Step 1 of 3");
    await userEvent.click(screen.getByRole("button", { name: "Next step" }));
    expect(JSON.parse(screen.getByTestId("viewport").dataset.offsets!)).toEqual({ "P-002": [0, 1000, 0] });
    // run the slide to its end (about 600 ms)
    let now = 0;
    for (let i = 0; i < 20 && frames.length; i++) {
      now += 100;
      await act(async () => frames.splice(0).forEach((cb) => cb(now)));
    }
    await waitFor(() => expect(JSON.parse(screen.getByTestId("viewport").dataset.offsets!)).toEqual({}));
  });

  it("[WEB-FRONTEND-192.S1] outcomes are worded honestly", async () => {
    stubMotion(true);
    setup(vi.fn(async () => plan(step(0, "P-001"), step(1, "P-002"), step(2, "P-003", { status: "blocked", blocked_by: "P-001" }), step(3, "P-004", { status: "inconclusive", reason: "conflicting_directions", samples: null }))));
    await openAssembly();
    await screen.findByText("Step 1 of 4");
    const next = screen.getByRole("button", { name: "Next step" });
    await userEvent.click(next);
    expect(dock()).toHaveTextContent("No collision found at 11 sampled positions along the path");
    await userEvent.click(next);
    expect(dock()).toHaveTextContent("Path blocked by P-001");
    await userEvent.click(next);
    expect(dock()).toHaveTextContent("Not proven within the supported motion model");
    expect(dock().textContent).not.toMatch(/impossible|cannot be assembled/i);
  });
});
