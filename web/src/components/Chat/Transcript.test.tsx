import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { fixtures } from "../../api/fixtures";
import type { AgentEvent } from "../../api/types";
import { fakeApi, memoryStorage } from "./testApi";
import { createFakeFeed, Harness } from "./testHarness";

const ev = (seq: number, rest: object) =>
  ({ run_id: "run-new", project_id: "proj-1", seq, ts: `2026-12-14T10:00:0${seq}.000Z`, ...rest }) as AgentEvent;
const started = ev(1, { type: "run.started", payload: { user_message_id: "m9", provider: "scripted", model: "s" } });
const usage = { input_tokens: 1, output_tokens: 1, iterations: 1, tool_calls: 0 };
const chatRegion = () => screen.getByRole("region", { name: "Design chat" });

function setup(over: Parameters<typeof fakeApi>[0] = {}) {
  const feed = createFakeFeed();
  const api = fakeApi({ listRuns: vi.fn(async () => []), getMessages: vi.fn(async () => []), ...over });
  render(<Harness api={api} storage={memoryStorage({ "timber.projectId": fixtures.project.id })} useRunFeed={feed.useRunFeed} />);
  return { api, feed, user: userEvent.setup() };
}

async function sendOne(user: ReturnType<typeof userEvent.setup>, text = "Add a shelf") {
  await screen.findByText(fixtures.project.name);
  await user.type(screen.getByRole("textbox", { name: "Message" }), `${text}{Enter}`);
  await within(chatRegion()).findByText("Run #1");
}

describe("chat transcript", () => {
  it("[WEB-FRONTEND-008.S1] the streaming answer grows and is replaced by the final message in one live region", async () => {
    const { feed, user } = setup();
    await sendOne(user);
    await act(async () => feed.push("run-new", started, ev(2, { type: "assistant.delta", payload: { message_id: "msg-1", text: "Adding " } })));
    const live = within(chatRegion()).getByText("Adding").closest("[aria-live='polite']") as HTMLElement;
    expect(live).not.toBeNull();
    await act(async () => feed.push("run-new", ev(3, { type: "assistant.delta", payload: { message_id: "msg-1", text: "a shelf." } })));
    expect(live).toHaveTextContent("Adding a shelf.");
    await act(async () =>
      feed.push("run-new", ev(4, { type: "assistant.message", payload: { message_id: "msg-1", text: "Added a shelf." } })),
    );
    expect(live).toHaveTextContent("Added a shelf.");
    expect(within(chatRegion()).getAllByText("Added a shelf.")).toHaveLength(1);
  });

  it("[WEB-FRONTEND-008.S2] a reload during an active run renders it from stored events and follows from seq 7", async () => {
    const stored = fixtures.run.success.events.slice(0, 7);
    const { feed } = setup({
      listRuns: vi.fn(async () => [{ run_id: "run-1", status: "running" as const, created_at: "2026-12-14T10:00:00Z" }]),
      getMessages: vi.fn(async () => fixtures.messages.slice(0, 1)),
      getRun: vi.fn(async () => ({ ...fixtures.run.success, status: "running" as const, events: stored })),
    });
    expect(await within(chatRegion()).findByText("Run #1")).toBeInTheDocument();
    expect(within(chatRegion()).getByText("Added a shelf.")).toBeInTheDocument();
    const call = feed.calls.find((c) => c.runId === "run-1");
    expect(call?.follow).toBe(true);
    expect(call?.initialEvents.at(-1)?.seq).toBe(7);
  });

  it("[WEB-FRONTEND-008.S3] a stored assistant message is not rendered twice and the user message precedes its card", async () => {
    setup({
      listRuns: vi.fn(async () => [fixtures.runs[0]!]),
      getMessages: vi.fn(async () => fixtures.messages.slice(0, 2)), // user + assistant "Added a shelf."
    });
    await within(chatRegion()).findByText("Run #1");
    expect(within(chatRegion()).getAllByText("Added a shelf.")).toHaveLength(1);
    const userItem = within(chatRegion()).getByText("Add a shelf").closest("li") as HTMLElement;
    expect(userItem.nextElementSibling).toHaveTextContent("Run #1");
  });

  it("[WEB-FRONTEND-008.S4] a failed run with no assistant text still shows its card", async () => {
    setup({
      listRuns: vi.fn(async () => [fixtures.runs[1]!]),
      getMessages: vi.fn(async () => fixtures.messages.slice(2)), // only the user message of run-2
    });
    const heading = await within(chatRegion()).findByRole("heading", { name: "Run #1" });
    expect(within(heading.parentElement as HTMLElement).getByText("failed")).toBeInTheDocument();
    expect(within(chatRegion()).getByText("make it thicker")).toBeInTheDocument();
  });
});

describe("cancel and failure", () => {
  it("[WEB-FRONTEND-014.S1] Stop cancels the run, the card says cancelled and the composer is free again", async () => {
    const { api, feed, user } = setup();
    await sendOne(user);
    await user.click(screen.getByRole("button", { name: "Stop" }));
    expect(api.cancelRun).toHaveBeenCalledTimes(1);
    expect(api.cancelRun).toHaveBeenCalledWith("run-new");
    await act(async () =>
      feed.push("run-new", started, ev(2, { type: "run.finished", payload: { status: "cancelled", error: null, usage } })),
    );
    const heading = within(chatRegion()).getByRole("heading", { name: "Run #1" });
    expect(within(heading.parentElement as HTMLElement).getByText("cancelled")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Send" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Stop" })).not.toBeInTheDocument();
  });

  it("[WEB-FRONTEND-014.S2] a failed run shows its error in an alert", async () => {
    const { feed, user } = setup();
    await sendOne(user);
    await act(async () =>
      feed.push("run-new", started, ev(2, { type: "run.finished", payload: { status: "failed", error: "provider timeout", usage } })),
    );
    const heading = within(chatRegion()).getByRole("heading", { name: "Run #1" });
    expect(within(heading.parentElement as HTMLElement).getByText("failed")).toBeInTheDocument();
    expect(within(chatRegion()).getByRole("alert")).toHaveTextContent("provider timeout");
  });
});
