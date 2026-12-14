import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/client";
import { fixtures } from "../../api/fixtures";
import { fakeApi, memoryStorage } from "./testApi";
import { createFakeFeed, Harness } from "./testHarness";

function setup(over: Parameters<typeof fakeApi>[0] = {}) {
  const api = fakeApi({ listRuns: vi.fn(async () => []), getMessages: vi.fn(async () => []), ...over });
  const feed = createFakeFeed();
  const storage = memoryStorage({ "timber.projectId": fixtures.project.id });
  render(<Harness api={api} storage={storage} useRunFeed={feed.useRunFeed} />);
  return { api, feed, user: userEvent.setup() };
}

const box = () => screen.getByRole("textbox", { name: "Message" });
const convo = () => within(screen.getByRole("list", { name: "Conversation" }));
const sendButton = () => screen.getByRole("button", { name: /^(Send|Working…)$/ });

describe("composer", () => {
  it("[WEB-FRONTEND-003.S1] Enter submits, the message is appended on 202 and the new run is followed", async () => {
    const { api, feed, user } = setup();
    await screen.findByText(fixtures.project.name);
    await user.type(box(), "Add a shelf{Shift>}{Enter}{/Shift}ok");
    expect(api.startRun).not.toHaveBeenCalled();
    expect(box()).toHaveValue("Add a shelf\nok");
    await user.clear(box());
    await user.type(box(), "Add a shelf{Enter}");
    expect(api.startRun).toHaveBeenCalledWith(fixtures.project.id, "Add a shelf");
    expect(await convo().findByText("Add a shelf")).toBeInTheDocument();
    expect(box()).toHaveValue("");
    expect(feed.calls.some((c) => c.runId === "run-new" && c.follow)).toBe(true);
  });

  it("[WEB-FRONTEND-003.S2] whitespace-only input cannot be sent", async () => {
    const { api, user } = setup();
    await screen.findByText(fixtures.project.name);
    await user.type(box(), "   {Enter}");
    expect(sendButton()).toBeDisabled();
    expect(api.startRun).not.toHaveBeenCalled();
  });

  it("[WEB-FRONTEND-003.S3] an active run locks the composer and offers Stop", async () => {
    const { user } = setup();
    await screen.findByText(fixtures.project.name);
    await user.type(box(), "Add a shelf{Enter}");
    await convo().findByText("Run #1");
    expect(sendButton()).toHaveTextContent("Working…");
    expect(sendButton()).toBeDisabled();
    expect(screen.getByRole("button", { name: "Stop" })).toBeEnabled();
  });

  it("[WEB-FRONTEND-003.S4] a 409 is announced, adds no message and keeps the text", async () => {
    const { user } = setup({ startRun: vi.fn(async () => Promise.reject(new ApiError(409, "conflict"))) });
    await screen.findByText(fixtures.project.name);
    await user.type(box(), "Another one{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent("A run is already active");
    expect(convo().queryByText("Another one")).not.toBeInTheDocument();
    expect(box()).toHaveValue("Another one");
  });

  it("[WEB-FRONTEND-003.S5] the composer is disabled while the POST is in flight", async () => {
    let resolve!: (v: { run_id: string }) => void;
    const startRun = vi.fn(() => new Promise<{ run_id: string }>((r) => (resolve = r)));
    const { user } = setup({ startRun });
    await screen.findByText(fixtures.project.name);
    await user.type(box(), "Slow one{Enter}");
    expect(sendButton()).toBeDisabled();
    await user.type(box(), "{Enter}");
    expect(startRun).toHaveBeenCalledTimes(1);
    expect(convo().queryByText("Slow one")).not.toBeInTheDocument();
    await act(async () => resolve({ run_id: "run-new" }));
    expect(await convo().findByText("Slow one")).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-003.S6] 422 and network failures are announced and add nothing", async () => {
    const startRun = vi
      .fn()
      .mockRejectedValueOnce(new ApiError(422, "message: field required"))
      .mockRejectedValueOnce(new ApiError(0, "Failed to fetch"));
    const { user } = setup({ startRun });
    await screen.findByText(fixtures.project.name);
    await user.type(box(), "Bad one{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent("message: field required");
    expect(box()).toHaveValue("Bad one");
    await user.type(box(), "{Enter}");
    expect(await screen.findByText(/Could not reach the server/)).toBeInTheDocument();
    expect(convo().queryByText("Bad one")).not.toBeInTheDocument();
    expect(box()).toHaveValue("Bad one");
  });
});
