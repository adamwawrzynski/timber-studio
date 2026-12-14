import { act, render, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fixtures } from "../api/fixtures";
import { useReducedMotion } from "../state/useReducedMotion";
import { ViewportControls } from "./Viewport";
import { useRevisionTransition } from "./useRevisionTransition";

const orbit = vi.hoisted(() => vi.fn());
vi.mock("@react-three/drei", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@react-three/drei")>()),
  OrbitControls: (props: object) => {
    orbit(props);
    return null;
  },
}));

const before = fixtures.revision3Parts.parts.slice(0, 2);
const after = fixtures.revision3Parts.parts;

beforeEach(() => {
  orbit.mockClear();
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: true,
    media: query,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
});

describe("reduced motion", () => {
  it("[WEB-FRONTEND-015.S3] reduced motion swaps revisions at once and disables orbit damping and auto-rotate", () => {
    const reduced = renderHook(() => useReducedMotion()).result.current;
    expect(reduced).toBe(true);

    const { result, rerender } = renderHook(({ parts }) => useRevisionTransition(parts, reduced), {
      initialProps: { parts: before },
    });
    rerender({ parts: after });
    expect(result.current.to).toBe(after);
    expect(result.current.from).toBeNull();
    expect(result.current.progress).toBe(1);

    render(<ViewportControls reducedMotion={reduced} />);
    expect(orbit).toHaveBeenCalledWith(expect.objectContaining({ enableDamping: false, autoRotate: false }));
  });

  it("cross-fades over 300 ms when motion is allowed, keeping the previous parts until done", () => {
    const { result, rerender } = renderHook(({ parts }) => useRevisionTransition(parts, false), {
      initialProps: { parts: before },
    });
    rerender({ parts: after });
    expect(result.current.from).toBe(before);
    expect(result.current.progress).toBe(0);
    act(() => result.current.tick(150));
    expect(result.current.progress).toBeCloseTo(0.5, 5);
    act(() => result.current.tick(200));
    expect(result.current.from).toBeNull();
    expect(result.current.progress).toBe(1);
  });
});
