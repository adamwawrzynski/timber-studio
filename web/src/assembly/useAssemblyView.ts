import { useEffect, useMemo, useState } from "react";
import type { Assembly, AssemblyStep } from "../api/types";
import { useReducedMotion } from "../state/useReducedMotion";
import { assemblyScene } from "./scene";

export interface AssemblyApi {
  getAssembly: (projectId: string, number: number) => Promise<Assembly>;
}

const SLIDE_MS = 600;

/** 0 -> 1 over SLIDE_MS each time `key` changes; always 1 under reduced motion (steps jump). */
function useSlide(key: unknown, reduced: boolean): number {
  const [state, setState] = useState({ key, p: 1 });
  if (state.key !== key) setState({ key, p: reduced ? 1 : 0 });
  const done = reduced || state.p >= 1;
  useEffect(() => {
    if (done) return;
    let frame = 0;
    let last: number | null = null;
    const tick = (now: number) => {
      const dt = last === null ? 0 : now - last;
      last = now;
      setState((s) => (s.key === key ? { key, p: Math.min(1, s.p + dt / SLIDE_MS) } : s));
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [key, done]);
  return done ? 1 : state.p;
}

/** The assembly plan of the displayed revision (loaded only while `active`), the selected step and the viewport scene for it. */
export function useAssemblyView(api: AssemblyApi, projectId: string | null, revision: number | null, active: boolean) {
  const [loaded, setLoaded] = useState<{ key: string; steps: AssemblyStep[] | null; failed: boolean } | null>(null);
  const [selected, setSelected] = useState(0);
  const reduced = useReducedMotion();
  const key = `${projectId}/${revision}`;

  useEffect(() => {
    if (!active || projectId === null || revision === null) return;
    let stale = false;
    api.getAssembly(projectId, revision).then(
      (a) => !stale && setLoaded({ key, steps: a.steps, failed: false }),
      () => !stale && setLoaded({ key, steps: null, failed: true }),
    );
    return () => {
      stale = true;
    };
  }, [api, active, projectId, revision, key]);

  const current = loaded?.key === key ? loaded : null;
  const steps = current?.steps ?? null;
  const index = steps ? Math.min(selected, Math.max(steps.length - 1, 0)) : 0;
  const progress = useSlide(`${key}#${index}`, reduced);
  const scene = useMemo(() => (steps ? assemblyScene(steps, index, progress) : null), [steps, index, progress]);
  return { steps, failed: current?.failed ?? false, index, select: setSelected, scene };
}

export type AssemblyView = ReturnType<typeof useAssemblyView>;
