import { type Tool, VIEWS, type ViewName } from "./cameraMath";

export type ShortcutAction =
  | { type: "tool"; tool: Tool }
  | { type: "fit" }
  | { type: "isolate" }
  | { type: "hide" }
  | { type: "lock" }
  | { type: "view"; view: ViewName }
  | { type: "clear" }
  | { type: "help" };

/** Single-key shortcuts (ux-spec §10); `lock` exists only when the app can lock parts. */
export function shortcutAction(key: string, ctx: { hasLock: boolean }): ShortcutAction | null {
  const k = key.length === 1 ? key.toLowerCase() : key;
  if (k === "v") return { type: "tool", tool: "select" };
  if (k === "f") return { type: "fit" };
  if (k === "i") return { type: "isolate" };
  if (k === "h") return { type: "hide" };
  if (k === "l") return ctx.hasLock ? { type: "lock" } : null;
  if (k === "Escape") return { type: "clear" };
  if (k === "?") return { type: "help" };
  const n = Number(k);
  return Number.isInteger(n) && n >= 1 && n <= VIEWS.length ? { type: "view", view: VIEWS[n - 1]! } : null;
}

/** Keys that stay active when the user has switched shortcuts off (so help and Escape remain reachable). */
export const ALWAYS_ON: ReadonlySet<ShortcutAction["type"]> = new Set(["clear", "help"]);

const NON_TEXT_INPUTS = new Set(["checkbox", "radio", "range", "button", "submit", "reset"]);

/** A text field: shortcut keys belong to it. Checkboxes, radios and sliders are not text fields. */
export const isTypingTarget = (el: EventTarget | null): boolean =>
  el instanceof HTMLElement &&
  (el.isContentEditable || ["TEXTAREA", "SELECT"].includes(el.tagName) || (el instanceof HTMLInputElement && !NON_TEXT_INPUTS.has(el.type)));
