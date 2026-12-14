import { act, render, renderHook, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { fixtures } from "../api/fixtures";
import { createFakeFeed, Harness } from "../components/Chat/testHarness";
import { viewFromEvents } from "../components/Chat/testRunView";
import type { Revision } from "../api/types";
import { fakeApi, memoryStorage, notFound } from "../components/Chat/testApi";
import { Viewport } from "../viewport/Viewport";
import { useProject } from "./useProject";

vi.mock("@react-three/fiber", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@react-three/fiber")>()),
  Canvas: () => <div data-testid="canvas" />,
}));

describe("project bootstrap", () => {
  it("[WEB-FRONTEND-002.S1] first visit creates a project and shows its name", async () => {
    const api = fakeApi({ listRuns: vi.fn(async () => []), getMessages: vi.fn(async () => []) });
    const storage = memoryStorage();
    render(<Harness api={api} storage={storage} useRunFeed={createFakeFeed().useRunFeed} />);
    expect(await screen.findByText(fixtures.project.name)).toBeInTheDocument();
    expect(api.createProject).toHaveBeenCalledTimes(1);
    expect(storage.getItem("timber.projectId")).toBe(fixtures.project.id);
  });

  it("[WEB-FRONTEND-002.S2] a stored project with no messages is reused", async () => {
    const api = fakeApi({ listRuns: vi.fn(async () => []), getMessages: vi.fn(async () => []) });
    const storage = memoryStorage({ "timber.projectId": fixtures.project.id });
    render(<Harness api={api} storage={storage} useRunFeed={createFakeFeed().useRunFeed} />);
    expect(await screen.findByText(fixtures.project.name)).toBeInTheDocument();
    expect(api.createProject).not.toHaveBeenCalled();
    expect(api.getProject).toHaveBeenCalledWith(fixtures.project.id);
    expect(screen.queryByText("Run #1")).not.toBeInTheDocument();
    expect(storage.getItem("timber.projectId")).toBe(fixtures.project.id);
  });

  it("[WEB-FRONTEND-002.S3] an unknown stored project is replaced by a new one", async () => {
    const api = fakeApi({
      getProject: vi.fn(async (id: string) => {
        if (id === "gone") throw notFound();
        return { project: fixtures.project, current_revision: null };
      }),
      listRuns: vi.fn(async () => []),
      getMessages: vi.fn(async () => []),
    });
    const storage = memoryStorage({ "timber.projectId": "gone" });
    render(<Harness api={api} storage={storage} useRunFeed={createFakeFeed().useRunFeed} />);
    expect(await screen.findByText(fixtures.project.name)).toBeInTheDocument();
    expect(api.createProject).toHaveBeenCalledTimes(1);
    expect(storage.getItem("timber.projectId")).toBe(fixtures.project.id);
    expect(screen.queryByText("Run #1")).not.toBeInTheDocument();
    expect(ApiError).toBeDefined();
  });

  it("[WEB-FRONTEND-002.S4] a stored project with messages is not restored", async () => {
    const fresh = { id: "proj-9", name: "Untitled design", created_at: "2026-12-15T09:00:00Z" };
    const api = fakeApi({ createProject: vi.fn(async () => fresh) }); // default getMessages: three stored messages
    const storage = memoryStorage({ "timber.projectId": fixtures.project.id });
    render(<Harness api={api} storage={storage} useRunFeed={createFakeFeed().useRunFeed} />);
    expect(await screen.findByText("Untitled design")).toBeInTheDocument();
    expect(api.createProject).toHaveBeenCalledTimes(1);
    expect(storage.getItem("timber.projectId")).toBe("proj-9");
    expect(screen.queryByText("Add a shelf")).not.toBeInTheDocument();
    expect(screen.queryByText("Run #1")).not.toBeInTheDocument();
    expect(api.getRun).not.toHaveBeenCalled();
  });
});

describe("send with part context", () => {
  it("prefixes the request with the selected part id and shows the text as sent", async () => {
    const api = fakeApi({ listRuns: vi.fn(async () => []), getMessages: vi.fn(async () => []) });
    const { result } = renderHook(() => useProject(api, memoryStorage({ "timber.projectId": fixtures.project.id })));
    await waitFor(() => expect(result.current.project).not.toBeNull());
    await act(async () => void (await result.current.send("make it thicker", "P-001")));
    expect(api.startRun).toHaveBeenCalledWith(fixtures.project.id, "@P-001 make it thicker");
    expect(result.current.transcript.some((i) => i.kind === "user" && i.message.text === "@P-001 make it thicker")).toBe(true);
  });
});

describe("revision swap", () => {
  it("[WEB-FRONTEND-009.S3] keeps the old revision until the new fetch resolves and on failure raises the revision alert", async () => {
    const rev = (number: number): Revision => ({ ...fixtures.revision3Parts, id: `rev-${number}`, number });
    let resolve2!: (r: Revision) => void;
    const api = fakeApi({
      listRuns: vi.fn(async () => []),
      getMessages: vi.fn(async () => []),
      getProject: vi.fn(async () => ({ project: fixtures.project, current_revision: rev(1) })),
      getRevision: vi.fn((_id: string, n: number): Promise<Revision> => (n === 2 ? new Promise((res) => (resolve2 = res)) : Promise.reject(new Error("boom")))),
    });
    const { result } = renderHook(() => useProject(api, memoryStorage({ "timber.projectId": fixtures.project.id })));
    await waitFor(() => expect(result.current.currentRevision?.number).toBe(1));
    const runWith = (n: number) => ({ ...viewFromEvents("r", []), revisions: [{ id: `rev-${n}`, number: n, summary: "", stepId: "s", partsChanged: [] }] });

    act(() => result.current.reportRun(runWith(2)));
    expect(result.current.currentRevision?.number).toBe(1); // still revision 1 while request 2 is pending
    await act(async () => resolve2(rev(2)));
    expect(result.current.currentRevision?.number).toBe(2);
    expect(result.current.alert).toBeNull();

    act(() => result.current.reportRun(runWith(3)));
    await waitFor(() => expect(result.current.alert).toBe("Could not load the latest revision."));
    expect(result.current.currentRevision?.number).toBe(2); // failure keeps revision 2

    const noop = () => {};
    render(<Viewport parts={[]} selectedId={null} onSelect={noop} onClear={noop} revisionError />);
    expect(screen.getByRole("alert")).toHaveTextContent("Couldn't load the new revision");
  });
});
