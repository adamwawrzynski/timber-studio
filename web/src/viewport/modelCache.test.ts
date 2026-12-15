import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearModelCache, loadRevisionModel } from "./modelCache";
import { glbBytes } from "./testModel";

const bytes = glbBytes;
const ok = () => Promise.resolve({ ok: true, status: 200, arrayBuffer: async () => bytes() } as Response);
const unavailable = () => Promise.resolve({ ok: false, status: 503, arrayBuffer: async () => new ArrayBuffer(0) } as Response);

beforeEach(clearModelCache);

describe("modelCache", () => {
  it("[WEB-FRONTEND-110.S1] a backend GLB parses into part-named nodes", async () => {
    const fetchFn = vi.fn(ok);
    const root = await loadRevisionModel("proj-1", 3, fetchFn);
    expect(fetchFn).toHaveBeenCalledWith("/api/projects/proj-1/revisions/3/model.glb");
    expect(root?.children.map((n) => n.name)).toEqual(["P-001", "P-002", "P-003"]);
    expect(root?.children.every((n) => n.type === "Mesh")).toBe(true);
  });

  it("[WEB-FRONTEND-112.S1] one fetch per project and revision", async () => {
    const fetchFn = vi.fn(ok);
    await loadRevisionModel("proj-1", 1, fetchFn);
    await loadRevisionModel("proj-1", 1, fetchFn);
    expect(fetchFn).toHaveBeenCalledTimes(1);
    await loadRevisionModel("proj-1", 2, fetchFn);
    expect(fetchFn).toHaveBeenCalledTimes(2);
  });

  it("[WEB-FRONTEND-112.S2] a 503 yields null and is retried next time", async () => {
    const fetchFn = vi.fn(unavailable);
    expect(await loadRevisionModel("proj-1", 1, fetchFn)).toBeNull();
    expect(await loadRevisionModel("proj-1", 1, fetchFn)).toBeNull();
    expect(fetchFn).toHaveBeenCalledTimes(2);
  });
});
