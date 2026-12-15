import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { fixtures, verificationReport } from "./api/fixtures";
import type { AgentEvent, VerificationAnswer } from "./api/types";
import { createFakeFeed, expandRuns } from "./components/Chat/testHarness";
import { fakeApi, memoryStorage } from "./components/Chat/testApi";
import { PROJECT_KEY } from "./state/useProject";

// The WebGL canvas cannot render in jsdom; the stub exposes the parts it was given and lets a test select one.
vi.mock("./viewport/Viewport", () => ({
  Viewport: ({ parts, onSelect, onAsk }: { parts: { id: string; name: string }[]; onSelect: (id: string) => void; onAsk?: () => void }) => (
    <div data-testid="viewport" data-parts={parts.map((p) => p.id).join(",")}>
      <button type="button" onClick={onAsk}>
        Ask about this
      </button>
      {parts.map((p) => (
        <button key={p.id} type="button" onClick={() => onSelect(p.id)}>
          Select {p.name}
        </button>
      ))}
    </div>
  ),
}));

const noReport = async (): Promise<VerificationAnswer> => ({ revision_number: 3, report: null, stale: false });

function setup(over: Parameters<typeof fakeApi>[0] = {}, getVerification: () => Promise<VerificationAnswer> = noReport, feed = createFakeFeed()) {
  const api = fakeApi(over);
  render(<App api={api} verificationApi={{ getVerification }} storage={memoryStorage({ [PROJECT_KEY]: fixtures.project.id })} projectId={fixtures.project.id} useRunFeed={feed.useRunFeed} />);
  return api;
}

const answer = (report: ReturnType<typeof verificationReport>): VerificationAnswer => ({ revision_number: report.revision_number, report, stale: false });
const ev = (runId: string, seq: number, e: Pick<AgentEvent, "type" | "payload">): AgentEvent =>
  ({ seq, run_id: runId, project_id: fixtures.project.id, ts: `2026-12-14T10:00:0${seq}.000Z`, ...e }) as AgentEvent;

describe("App", () => {
  it("renders the stored run card, the answer and the current revision's parts", async () => {
    setup({ getRun: vi.fn(async () => fixtures.run.errorStep) });
    await screen.findAllByRole("article");
    await waitFor(() => expect(screen.getByTestId("viewport")).toHaveAttribute("data-parts", "P-001,P-002,P-003"));
    expect(screen.getByRole("region", { name: "Design chat" })).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-015.S1] gives every button, tab and textbox an accessible name and defines the focus ring", async () => {
    setup({ getRun: vi.fn(async () => fixtures.run.errorStep) });
    await screen.findAllByRole("article");
    const controls = [...screen.getAllByRole("button"), ...screen.getAllByRole("tab"), ...screen.getAllByRole("textbox")];
    expect(controls.length).toBeGreaterThan(3);
    controls.forEach((el) => expect(el).toHaveAccessibleName());
    const css = readFileSync("src/styles/base.css", "utf8");
    expect(css).toMatch(/:focus-visible\s*{[^}]*outline:\s*2px solid var\(--primary\)[^}]*outline-offset:\s*2px/);
  });

  it("[WEB-FRONTEND-010.S2] sends the selected part as @id context and shows the chip", async () => {
    const api = setup();
    await userEvent.click(await screen.findByRole("button", { name: "Select Shelf" }));
    expect(screen.getByText("@P-003 Shelf")).toBeInTheDocument();
    await userEvent.type(screen.getByRole("textbox", { name: "Message" }), "make it thicker");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(api.startRun).toHaveBeenCalledWith(fixtures.project.id, "@P-003 make it thicker"));
  });

  it("[WEB-FRONTEND-020.S1] Ask about this prefills the composer and focuses it without sending", async () => {
    const api = setup();
    await userEvent.click(await screen.findByRole("button", { name: "Select Shelf" }));
    await userEvent.click(screen.getByRole("button", { name: "Ask about this" }));
    const input = screen.getByRole("textbox", { name: "Message" });
    expect(input).toHaveValue("Tell me about this part.");
    expect(input).toHaveFocus();
    expect(api.startRun).not.toHaveBeenCalled();
  });

  it("disables sending and shows the no-key callout when the server has no key", async () => {
    setup({ getConfig: vi.fn(async () => fixtures.config.anthropicNoKey) });
    await screen.findAllByRole("status");
    expect(within(screen.getByRole("region", { name: "Design chat" })).getByRole("button", { name: "Send" })).toBeDisabled();
  });

  it("[SETTINGS-009.S1] live_agent off disables the composer and explains why", async () => {
    const config = { ...fixtures.config.scripted, capabilities: { live_agent: false, byok: true, custom_code: false } };
    setup({ getConfig: vi.fn(async () => config) });
    expect(await screen.findByText(/replays recorded runs only/)).toBeInTheDocument();
    const chat = within(screen.getByRole("region", { name: "Design chat" }));
    await userEvent.setup().type(chat.getByRole("textbox"), "a table"); // an empty box disables Send anyway
    expect(chat.getByRole("button", { name: "Send" })).toBeDisabled();
  });

  it("opens a panel in place of the chat from the top bar and returns focus on Back to chat", async () => {
    setup();
    await screen.findAllByRole("status");
    const user = userEvent.setup();
    const opener = await screen.findByRole("button", { name: /requirements/i });
    await user.click(opener);
    await user.click(await screen.findByRole("button", { name: /back to chat/i }));
    expect(screen.queryByRole("button", { name: /back to chat/i })).not.toBeInTheDocument();
    expect(opener).toHaveFocus();
  });

  it("the demo's REPAIR then PASS run shows both pills and the chip follows the run's end", async () => {
    const repair = verificationReport({ verdict: "REPAIR", revision_number: 2, summary: "REPAIR - part_interference: overlap" });
    const pass = verificationReport({ revision_number: 3 });
    const step = (id: string, report: Record<string, unknown>, seq: number) => [
      ev("run-1", seq, { type: "step.started", payload: { step_id: id, kind: "check", name: "verify_design", phase: null, input: {} } }),
      ev("run-1", seq + 1, { type: "step.finished", payload: { step_id: id, status: "ok", output: report, duration_ms: 5, error: null } }),
    ];
    const started = ev("run-1", 1, { type: "run.started", payload: { user_message_id: "m1", provider: "scripted", model: "s" } });
    const finished = ev("run-1", 6, { type: "run.finished", payload: { status: "completed", error: null, usage: { input_tokens: 1, output_tokens: 1, iterations: 1, tool_calls: 1 } } });
    const detail = { run_id: "run-1", project_id: fixtures.project.id, status: "completed" as const, events: [started, ...step("v1", { ...repair }, 2), ...step("v2", { ...pass }, 4), finished] };
    const getVerification = vi.fn<() => Promise<VerificationAnswer>>().mockResolvedValueOnce(answer(repair)).mockResolvedValue(answer(pass));
    const feed = createFakeFeed();
    const api = setup({ getRun: vi.fn(async () => detail), listRuns: vi.fn(async () => [fixtures.runs[0]!]) }, getVerification, feed);
    await expandRuns();
    const lines = await screen.findAllByRole("button", { name: /verify_design/ });
    expect(within(lines[0]!).getByText("Needs repair")).toBeInTheDocument();
    expect(within(lines[1]!).getByText("Pass")).toBeInTheDocument();
    const chip = screen.getByRole("status", { name: "Design verification" });
    expect(await within(chip).findByText("Needs repair")).toBeInTheDocument();
    await userEvent.type(screen.getByRole("textbox", { name: "Message" }), "again");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(api.startRun).toHaveBeenCalled());
    expect(getVerification).toHaveBeenCalledTimes(1); // the new run is still running: no refetch yet
    feed.push("run-new", ev("run-new", 1, { type: "run.started", payload: { user_message_id: "m2", provider: "scripted", model: "s" } }));
    feed.push("run-new", ev("run-new", 2, { type: "run.finished", payload: { status: "completed", error: null, usage: { input_tokens: 1, output_tokens: 1, iterations: 1, tool_calls: 1 } } }));
    expect(await within(chip).findByText("Pass")).toBeInTheDocument();
  });

  describe("welcome", () => {
    const empty = { getMessages: vi.fn(async () => []), listRuns: vi.fn(async () => []) };
    const region = () => screen.findByRole("region", { name: "Getting started" });
    const desk = () => screen.findByRole("button", { name: "Design a small desk, 120 × 60 cm." });

    it("[WEB-FRONTEND-040.S1] an empty chat shows the welcome with the capability line and three examples", async () => {
      setup(empty);
      const welcome = within(await region());
      expect(welcome.getByText("Describe what you want to build.")).toBeInTheDocument();
      expect(welcome.getByText(/Photos and links aren't supported yet\./)).toBeInTheDocument();
      expect(welcome.getAllByRole("button")).toHaveLength(3);
    });

    it("[WEB-FRONTEND-040.S2] the welcome is gone once the chat has a message", async () => {
      setup();
      await screen.findAllByRole("article");
      expect(screen.queryByRole("region", { name: "Getting started" })).toBeNull();
      cleanup();
      setup(empty);
      await region();
      await userEvent.type(screen.getByRole("textbox", { name: "Message" }), "a desk{Enter}");
      await waitFor(() => expect(screen.queryByRole("region", { name: "Getting started" })).toBeNull());
    });

    it("[WEB-FRONTEND-041.S1] an example fills the composer and focuses it without sending", async () => {
      const api = setup(empty);
      await userEvent.click(await desk());
      const box = screen.getByRole("textbox", { name: "Message" });
      expect(box).toHaveValue("Design a small desk, 120 × 60 cm.");
      expect(box).toHaveFocus();
      expect(api.startRun).not.toHaveBeenCalled();
    });

    it("[WEB-FRONTEND-041.S2] the welcome and the no-key callout show together and examples still fill the composer", async () => {
      setup({ ...empty, getConfig: vi.fn(async () => fixtures.config.anthropicNoKey) });
      await region();
      expect(await screen.findByText("Live design needs a model key.")).toBeInTheDocument();
      await userEvent.click(await desk());
      expect(screen.getByRole("textbox", { name: "Message" })).toHaveValue("Design a small desk, 120 × 60 cm.");
    });

    it("[WEB-FRONTEND-042.S1] the placeholder asks for the furniture while empty and for a change afterwards", async () => {
      setup(empty);
      await region();
      const box = screen.getByRole("textbox", { name: "Message" });
      expect(box).toHaveAttribute("placeholder", "Describe the furniture you want to build…");
      await userEvent.type(box, "a desk{Enter}");
      await waitFor(() => expect(box).toHaveAttribute("placeholder", "Describe a change…"));
    });

    it("[WEB-FRONTEND-043.S1] the examples are keyboard-reachable buttons in a list, at least 44 px high", async () => {
      setup(empty);
      const welcome = within(await region());
      const items = welcome.getAllByRole("listitem");
      expect(items).toHaveLength(3);
      items.forEach((li) => expect(within(li).getByRole("button")).toBeInTheDocument());
      const first = welcome.getAllByRole("button")[0]!;
      for (let i = 0; i < 20 && document.activeElement !== first; i++) await userEvent.tab();
      expect(first).toHaveFocus();
      expect(readFileSync("src/components/Chat/Chat.css", "utf8")).toMatch(/\.welcome__chip\s*{[^}]*min-height:\s*44px/);
    });
  });
});
