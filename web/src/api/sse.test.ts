import { afterEach, describe, expect, it, vi } from "vitest";
import { fixtures } from "./fixtures";
import { subscribeRun } from "./sse";

const events = fixtures.run.success.events;
const frame = (e: (typeof events)[number]) => `id: ${e.seq}\nevent: agent_event\ndata: ${JSON.stringify(e)}\n\n`;

/** Body that delivers `text` split into chunks at the given byte offsets; records cancellation. */
function body(text: string, cuts: number[] = [], keepOpen = false) {
  const bytes = new TextEncoder().encode(text);
  const edges = [0, ...cuts, bytes.length];
  const state = { cancelled: false };
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (let i = 0; i < edges.length - 1; i++) controller.enqueue(bytes.slice(edges[i], edges[i + 1]));
      if (!keepOpen) controller.close(); // a live server connection stays open after the last frame
    },
    cancel() {
      state.cancelled = true;
    },
  });
  return { stream, state };
}

const mockFetch = (b: ReturnType<typeof body>) => {
  const fn = vi.fn().mockResolvedValue(new Response(b.stream, { status: 200 }));
  vi.stubGlobal("fetch", fn);
  return fn;
};

async function collect(it: AsyncIterable<unknown>) {
  const out: unknown[] = [];
  for await (const e of it) out.push(e);
  return out;
}

afterEach(() => vi.unstubAllGlobals());

describe("subscribeRun", () => {
  it("[WEB-FRONTEND-004.S1] parses frames split at arbitrary byte boundaries, skipping comments and partial frames", async () => {
    const second = { ...events[1]!, payload: { ...events[1]!.payload, name: "zażółć" } } as (typeof events)[number];
    const text = `: keep-alive\n\n${frame(events[0]!)}${frame(second)}${frame(events[2]!).slice(0, 30)}`;
    const bytes = new TextEncoder().encode(text);
    const midChar = bytes.indexOf(0xc5) + 1; // between the two bytes of "ż"
    const b = body(text, [3, 17, 18, 90, midChar, midChar + 40]);
    const fetchFn = mockFetch(b);
    const got = await collect(subscribeRun("run-1", 0, new AbortController().signal));
    expect(got).toEqual([events[0], second]);
    expect(fetchFn).toHaveBeenCalledWith("/api/runs/run-1/events?after=0", expect.anything());
  });

  it("[WEB-FRONTEND-004.S3] resolves and cancels the connection after run.finished, ignoring later frames", async () => {
    const all = events.map(frame).join("") + frame({ ...events[0]!, seq: 99 });
    const b = body(all, [], true);
    const fetchFn = mockFetch(b);
    const got = (await collect(subscribeRun("run-1", 0, new AbortController().signal))) as typeof events;
    expect(got.map((e) => e.seq)).toEqual(events.map((e) => e.seq));
    expect(got.at(-1)!.type).toBe("run.finished");
    expect(b.state.cancelled).toBe(true);
    expect(fetchFn).toHaveBeenCalledTimes(1);
  });

  it("throws on a non-ok response so the caller can retry", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("nope", { status: 404 })));
    await expect(collect(subscribeRun("run-x", 0, new AbortController().signal))).rejects.toThrow(/404/);
  });
});
