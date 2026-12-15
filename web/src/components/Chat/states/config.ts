import type { Config } from "../../../api/types";

/** The composer is disabled when the server has no model key or the live agent is turned off (null = config not loaded yet). */
export function composerDisabled(config: Config | null): boolean {
  return config?.has_key === false || config?.capabilities?.live_agent === false;
}
