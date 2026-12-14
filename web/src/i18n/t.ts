import { en } from "./en";

let overrides: Record<string, string> = {};
const warned = new Set<string>();

/** Test hook: replaces the override layer (pass `{}` to reset) and forgets which missing keys were warned about. */
export function setCatalog(partial: Record<string, string>): void {
  overrides = partial;
  warned.clear();
}

export function t(key: string, params?: Record<string, string | number>): string {
  const template = overrides[key] ?? en[key];
  if (template === undefined) {
    if (import.meta.env.DEV && !warned.has(key)) {
      warned.add(key);
      console.warn(`[i18n] missing key: ${key}`);
    }
    return key;
  }
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    params && name in params ? String(params[name]) : match,
  );
}
