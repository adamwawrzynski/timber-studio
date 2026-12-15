import type { SettingsApi } from "./api";

/** "Raise limit": the backend raises the limits first, then the run continues under the new budget. */
export async function raiseLimitThenContinue(api: Pick<SettingsApi, "raiseBudget">, cont: () => void | Promise<void>): Promise<void> {
  await api.raiseBudget();
  await cont();
}
