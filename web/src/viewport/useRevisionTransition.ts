import { useCallback, useState } from "react";

const FADE_MS = 300;

interface State<T> {
  to: T;
  from: T | null;
  progress: number;
}

/**
 * Cross-fade state machine: when the displayed revision (`parts`, any value; compared by identity) changes the previous parts stay in `from` (opacity 1 - progress)
 * while `to` fades in; `tick(deltaMs)` advances it (driven by useFrame). Reduced motion swaps at once.
 */
export function useRevisionTransition<T>(parts: T, reducedMotion: boolean) {
  const [state, setState] = useState<State<T>>({ to: parts, from: null, progress: 1 });
  if (parts !== state.to) {
    setState(reducedMotion ? { to: parts, from: null, progress: 1 } : { to: parts, from: state.to, progress: 0 });
  }
  const tick = useCallback((deltaMs: number) => {
    setState((s) => {
      if (s.from === null) return s;
      const progress = s.progress + deltaMs / FADE_MS;
      return progress >= 1 ? { to: s.to, from: null, progress: 1 } : { ...s, progress };
    });
  }, []);
  return { ...state, tick };
}
