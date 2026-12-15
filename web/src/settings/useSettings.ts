import { useCallback, useEffect, useState } from "react";
import type { SettingsApi } from "./api";
import type { ModelCatalog, RuntimeSettings } from "./types";

export function useSettings(api: SettingsApi): { settings: RuntimeSettings | null; catalog: ModelCatalog | null; reload: () => void } {
  const [settings, setSettings] = useState<RuntimeSettings | null>(null);
  const [catalog, setCatalog] = useState<ModelCatalog | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    api.get().then((s) => live && setSettings(s), () => undefined);
    return () => {
      live = false;
    };
  }, [api, tick]);
  useEffect(() => {
    let live = true;
    api.models().then((c) => live && setCatalog(c), () => undefined);
    return () => {
      live = false;
    };
  }, [api]);
  const reload = useCallback(() => setTick((n) => n + 1), []);
  return { settings, catalog, reload };
}
