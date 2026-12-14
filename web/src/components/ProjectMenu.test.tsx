import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { fixtures } from "../api/fixtures";
import type { AgentEvent, ProjectSummary, Revision } from "../api/types";
import { PROJECT_KEY } from "../state/useProject";
import { fakeApi, memoryStorage } from "./Chat/testApi";
import { createFakeFeed } from "./Chat/testHarness";

// The WebGL canvas cannot render in jsdom; the stub exposes the parts it was given.
vi.mock("../viewport/Viewport", () => ({
  Viewport: ({ parts }: { parts: { id: string }[] }) => <div data-testid="viewport" data-parts={parts.map((p) => p.id).join(",")} />,
}));

const NO_REPORT = { getVerification: async () => ({ revision_number: null, report: null, stale: false }) };
const proj = (id: string, name: string, over: Partial<ProjectSummary> = {}): ProjectSummary => ({
  id,
  name,
  created_at: "2026-12-14T10:00:00Z",
  updated_at: "2026-12-14T10:00:00Z",
  message_count: 0,
  revision_count: 0,
  ...over,
});
const hoursAgo = (n: number) => new Date(Date.now() - n * 3600_000).toISOString();

/** Backend double with two projects: proj-1 "Plant stand" (empty, shown first) and proj-2 "Bookshelf" (history). */
function setup(over: Parameters<typeof fakeApi>[0] = {}, props: { projectId?: string } = {}) {
  const feed = createFakeFeed();
  const api = fakeApi({
    listProjects: vi.fn(async () => [proj("proj-2", "Bookshelf", { message_count: 3, updated_at: hoursAgo(1) }), proj("proj-1", "Plant stand", { message_count: 2, updated_at: hoursAgo(3) })]),
    getProject: vi.fn(async (id: string) => ({
      project: { id, name: id === "proj-2" ? "Bookshelf" : "Plant stand", created_at: "2026-12-14T10:00:00Z" },
      current_revision: id === "proj-2" ? fixtures.revision3Parts : null,
    })),
    getMessages: vi.fn(async (id: string) => (id === "proj-2" ? fixtures.messages : [])),
    listRuns: vi.fn(async (id: string) => (id === "proj-2" ? fixtures.runs : [])),
    createProject: vi.fn(async () => ({ id: "proj-9", name: "Untitled design", created_at: "2026-12-15T09:00:00Z" })),
    ...over,
  });
  const storage = memoryStorage({ [PROJECT_KEY]: "proj-1" });
  render(<App api={api} storage={storage} verificationApi={NO_REPORT} useRunFeed={feed.useRunFeed} {...props} />);
  return { api, storage, feed, user: userEvent.setup() };
}

const trigger = () => screen.findByRole("button", { name: "Plant stand" });
const items = () => within(screen.getByRole("menu", { name: "Projects" })).getAllByRole("menuitem");
const ev = (seq: number, e: Pick<AgentEvent, "type" | "payload">): AgentEvent =>
  ({ seq, run_id: "run-new", project_id: "proj-1", ts: `2026-12-15T09:00:0${seq}.000Z`, ...e }) as AgentEvent;

describe("project menu", () => {
  it("[WEB-FRONTEND-050.S1] lists New project first, then the projects, with the current one marked", async () => {
    const { user } = setup();
    await user.click(await trigger());
    const [fresh, first, second] = items();
    expect(items()).toHaveLength(3);
    expect(fresh).toHaveTextContent("New project");
    expect(first).toHaveTextContent("Bookshelf");
    expect(first).not.toHaveAttribute("aria-current");
    expect(second).toHaveTextContent("Plant stand");
    expect(second).toHaveAttribute("aria-current", "true");
    expect(second).toHaveTextContent("3 hours ago");
    expect(second).toHaveTextContent("2 messages");
    expect(first).toHaveTextContent("1 hour ago");
  });

  it("[WEB-FRONTEND-050.S2] opens with Enter, moves with the arrow keys and Escape returns focus to the button", async () => {
    const { user } = setup();
    const button = await trigger();
    button.focus();
    await user.keyboard("{Enter}");
    expect(button).toHaveAttribute("aria-expanded", "true");
    await waitFor(() => expect(items()[0]).toHaveFocus());
    await user.keyboard("{ArrowDown}");
    expect(items()[1]).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(button).toHaveFocus();
  });

  it("[WEB-FRONTEND-050.S3] falls back to the current project when the list fails", async () => {
    const { user } = setup({ listProjects: vi.fn(async () => Promise.reject(new Error("down"))) });
    await user.click(await trigger());
    await waitFor(() => expect(items()).toHaveLength(2));
    expect(items()[0]).toHaveTextContent("New project");
    expect(items()[1]).toHaveTextContent("Plant stand");
    expect(screen.getByTestId("viewport")).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-050.S4] menu items are at least 44 px high", () => {
    const css = readFileSync("src/components/ProjectMenu.css", "utf8");
    const px = /\.project-menu__item\s*{[^}]*min-height:\s*(\d+)px/.exec(css)?.[1];
    expect(Number(px)).toBeGreaterThanOrEqual(44);
  });
});

describe("switching projects", () => {
  it("[WEB-FRONTEND-051.S1] choosing a project opens its conversation, parts and stores its id", async () => {
    const { user, storage } = setup();
    await user.click(await trigger());
    await user.click(screen.getByRole("menuitem", { name: /Bookshelf/ }));
    const chat = await screen.findByRole("region", { name: "Design chat" });
    await within(chat).findByText("Run #2");
    const order = within(chat)
      .getAllByText(/^(Add a shelf|make it thicker|Run #\d)$/)
      .map((el) => el.textContent);
    expect(order).toEqual(["Add a shelf", "Run #1", "make it thicker", "Run #2"]);
    expect(screen.getByTestId("viewport")).toHaveAttribute("data-parts", fixtures.revision3Parts.parts.map((p) => p.id).join(","));
    expect(storage.getItem(PROJECT_KEY)).toBe("proj-2");
    expect(screen.getByRole("button", { name: "Bookshelf" })).toBeInTheDocument();
  });

  it("[WEB-FRONTEND-051.S2] New project starts with an empty chat and viewport", async () => {
    const { user, api, storage } = setup({}, { projectId: "proj-2" });
    const chat = await screen.findByRole("region", { name: "Design chat" });
    await within(chat).findByText("Run #2");
    await user.click(screen.getByRole("button", { name: "Bookshelf" }));
    await user.click(screen.getByRole("menuitem", { name: "New project" }));
    expect(await screen.findByRole("region", { name: "Getting started" })).toBeInTheDocument();
    expect(api.createProject).toHaveBeenCalledTimes(1);
    expect(storage.getItem(PROJECT_KEY)).toBe("proj-9");
    expect(screen.queryByText("Run #1")).not.toBeInTheDocument();
    expect(screen.queryByText("Add a shelf")).not.toBeInTheDocument();
    expect(screen.getByTestId("viewport")).toHaveAttribute("data-parts", "");
  });

  it("[WEB-FRONTEND-051.S3] choosing the current project only closes the menu", async () => {
    const { user, api } = setup();
    await user.click(await trigger());
    const calls = api.getProject.mock.calls.length;
    await user.click(screen.getByRole("menuitem", { name: /Plant stand/ }));
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(api.getProject.mock.calls.length).toBe(calls);
    expect(api.createProject).not.toHaveBeenCalled();
  });

  it("[WEB-FRONTEND-051.S4] a late revision of the previous project's run is ignored after switching", async () => {
    const late: Revision = { ...fixtures.revision3Parts, id: "rev-5", number: 5, parts: fixtures.revision3Parts.parts.map((p, i) => ({ ...p, id: `X-00${i}` })) };
    let resolveLate!: (r: Revision) => void;
    const getRevision = vi.fn((): Promise<Revision> => new Promise((res) => (resolveLate = res)));
    const { user, feed } = setup({ getRevision });
    await user.type(await screen.findByRole("textbox", { name: "Message" }), "add a shelf{Enter}");
    await screen.findByText("Run #1");
    feed.push("run-new", ev(1, { type: "run.started", payload: { user_message_id: "m9", provider: "scripted", model: "s" } }));
    feed.push("run-new", ev(2, { type: "revision.created", payload: { revision_id: "rev-5", number: 5, summary: "Added Shelf", step_id: "step-1", parts_changed: ["P-003"] } }));
    await waitFor(() => expect(getRevision).toHaveBeenCalledWith("proj-1", 5));
    await user.click(screen.getByRole("button", { name: "Plant stand" }));
    await user.click(screen.getByRole("menuitem", { name: /Bookshelf/ }));
    await screen.findByRole("button", { name: "Bookshelf" });
    await waitFor(() => expect(screen.getByTestId("viewport")).toHaveAttribute("data-parts", "P-001,P-002,P-003"));
    resolveLate(late);
    await new Promise((r) => setTimeout(r, 0));
    expect(screen.getByTestId("viewport")).toHaveAttribute("data-parts", "P-001,P-002,P-003");
    expect(screen.getByRole("button", { name: "Send" })).toBeInTheDocument(); // not locked by the old project's running run
  });
});
