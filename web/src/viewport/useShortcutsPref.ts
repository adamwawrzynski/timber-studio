import { useState } from "react";

const KEY = "timber.shortcuts";

/** Whether viewport shortcuts are on; the choice persists in localStorage ("off" disables, anything else enables). */
export function useShortcutsPref(): [boolean, (on: boolean) => void] {
  const [on, setOn] = useState(() => {
    try {
      return localStorage.getItem(KEY) !== "off";
    } catch {
      return true;
    }
  });
  const set = (next: boolean) => {
    setOn(next);
    try {
      localStorage.setItem(KEY, next ? "on" : "off");
    } catch {
      /* private mode: the choice lasts for this session only */
    }
  };
  return [on, set];
}
