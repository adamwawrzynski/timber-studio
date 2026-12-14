import type { Config } from "../../../api/types";

/** The composer is disabled only when the server says it has no model key (null = config not loaded yet). */
export function composerDisabled(config: Config | null): boolean {
  return config?.has_key === false;
}
