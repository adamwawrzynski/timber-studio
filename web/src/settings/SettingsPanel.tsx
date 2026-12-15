import { ArrowLeft } from "lucide-react";
import { useId, useState } from "react";
import type { Config } from "../api/types";
import { t } from "../i18n/t";
import type { SettingsApi } from "./api";
import type { ModelCatalog, Provider, RuntimeSettings, SettingsPatch } from "./types";
import "./settings.css";

interface Props {
  api: SettingsApi;
  settings: RuntimeSettings;
  catalog: ModelCatalog | null;
  config: Config | null;
  onBack: () => void;
  /** The control that opened the panel; focus returns to it. */
  opener: HTMLElement | null;
  onChanged: () => void;
}

const PROVIDERS: Provider[] = ["anthropic", "openai"];
const TEST_KEYS = ["ok", "invalid_key", "no_key", "unreachable", "model_not_found", "unavailable"];

export function SettingsPanel({ api, settings, catalog, config, onBack, opener, onChanged }: Props) {
  const ids = { key: useId(), keyHint: useId(), keyError: useId() };
  const [provider, setProvider] = useState(settings.provider === "openai" ? "openai" : "anthropic");
  const [model, setModel] = useState(settings.model);
  const [maxIterations, setMaxIterations] = useState(String(settings.max_iterations));
  const [maxToolCalls, setMaxToolCalls] = useState(String(settings.max_tool_calls));
  const [maxContextTurns, setMaxContextTurns] = useState(String(settings.max_context_turns));
  const [maxContextTokens, setMaxContextTokens] = useState(String(settings.max_context_tokens));
  const [autonomy, setAutonomy] = useState(settings.autonomy);
  const [detail, setDetail] = useState(settings.detail_level);
  const [key, setKey] = useState("");
  const [keyError, setKeyError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const byok = config?.capabilities?.byok !== false;
  const customCodeOff = config?.capabilities?.custom_code === false;
  const info = catalog?.providers[provider]?.find((m) => m.id === model);
  const storage = config?.key_storage ? t(`settings.keyStored.${config.key_storage}`) : null;

  const back = () => {
    onBack();
    opener?.focus();
  };

  const iterations = Number.parseInt(maxIterations, 10);
  const toolCalls = Number.parseInt(maxToolCalls, 10);
  const contextTurns = Number.parseInt(maxContextTurns, 10);
  const contextTokens = Number.parseInt(maxContextTokens, 10);
  const changes = (): SettingsPatch => {
    const diff: SettingsPatch = {};
    if (provider !== settings.provider) diff.provider = provider as Provider;
    if (model !== settings.model) diff.model = model;
    // shortcut: a blank or invalid number is ignored (the backend still bounds 1..ceiling with a 422)
    if (Number.isFinite(iterations) && iterations !== settings.max_iterations) diff.max_iterations = iterations;
    if (Number.isFinite(toolCalls) && toolCalls !== settings.max_tool_calls) diff.max_tool_calls = toolCalls;
    if (Number.isFinite(contextTurns) && contextTurns !== settings.max_context_turns) diff.max_context_turns = contextTurns;
    if (Number.isFinite(contextTokens) && contextTokens !== settings.max_context_tokens) diff.max_context_tokens = contextTokens;
    if (autonomy !== settings.autonomy) diff.autonomy = autonomy;
    if (detail !== settings.detail_level) diff.detail_level = detail;
    return diff;
  };

  /** Sends the typed key; returns false (and shows the inline error) when it is rejected. */
  const sendKey = async (): Promise<boolean> => {
    if (!byok || key === "") return true;
    try {
      await api.putKey(provider as Provider, key);
    } catch (e) {
      setKeyError(e instanceof Error ? e.message : t("settings.error"));
      return false;
    }
    setKey("");
    setKeyError(null);
    return true;
  };

  const save = async () => {
    setMessage(null);
    const diff = changes();
    try {
      if (Object.keys(diff).length > 0) await api.patch(diff);
    } catch (e) {
      setMessage(e instanceof Error ? e.message : t("settings.error"));
      return;
    }
    const keyOk = await sendKey();
    onChanged();
    if (keyOk) setMessage(t("settings.saved"));
  };

  const test = async () => {
    setMessage(null);
    if (!(await sendKey())) return; // test what the user typed, not the previously stored key
    const result = await api.test().catch(() => ({ ok: false, reason: "unreachable" }) as const);
    const reason = result.ok ? "ok" : result.reason;
    setMessage(t(`settings.test.${TEST_KEYS.includes(reason) ? reason : "unavailable"}`));
  };

  const describedBy = [storage ? ids.keyHint : null, keyError ? ids.keyError : null].filter(Boolean).join(" ") || undefined;

  return (
    <section className="settings-panel" aria-label={t("settings.title")}>
      <div className="settings-panel__header">
        <h2 className="settings-panel__title">{t("settings.title")}</h2>
        <button type="button" className="settings-panel__button" onClick={back}>
          <ArrowLeft size={16} aria-hidden="true" /> {t("settings.back")}
        </button>
      </div>

      <div className="settings-panel__field">
        <label className="settings-panel__label" htmlFor="settings-provider">{t("settings.provider")}</label>
        <select
          id="settings-provider"
          className="settings-panel__control"
          value={provider}
          onChange={(e) => {
            setProvider(e.target.value);
            setModel(catalog?.defaults[e.target.value] ?? model);
          }}
        >
          {PROVIDERS.map((p) => (
            <option key={p} value={p}>{p === "anthropic" ? "Anthropic" : "OpenAI"}</option>
          ))}
        </select>
      </div>

      <div className="settings-panel__field">
        <label className="settings-panel__label" htmlFor="settings-model">{t("settings.model")}</label>
        <input id="settings-model" className="settings-panel__control" list="settings-models" value={model} onChange={(e) => setModel(e.target.value)} />
        <datalist id="settings-models">
          {(catalog?.providers[provider] ?? []).map((m) => (
            <option key={m.id} value={m.id}>{m.label}</option>
          ))}
        </datalist>
        <ul className="settings-panel__caps" aria-label={t("settings.capabilities")}>
          {info ? (
            <>
              <li className="settings-panel__cap">{t(info.vision ? "settings.cap.vision" : "settings.cap.noVision")}</li>
              <li className="settings-panel__cap">{t(info.tool_calling ? "settings.cap.tools" : "settings.cap.noTools")}</li>
            </>
          ) : (
            <li className="settings-panel__cap">{t("settings.cap.unknown")}</li>
          )}
        </ul>
      </div>

      {byok ? (
        <div className="settings-panel__field">
          <label className="settings-panel__label" htmlFor={ids.key}>{t("settings.key")}</label>
          <input
            id={ids.key}
            className="settings-panel__control"
            type="password"
            autoComplete="off"
            value={key}
            aria-invalid={keyError ? true : undefined}
            aria-describedby={describedBy}
            onChange={(e) => setKey(e.target.value)}
          />
          {storage && <p id={ids.keyHint} className="settings-panel__hint">{storage}</p>}
          {keyError && <p id={ids.keyError} role="alert" className="settings-panel__error">{keyError}</p>}
        </div>
      ) : (
        <p className="settings-panel__hint">{t("settings.keyManaged")}</p>
      )}

      <fieldset className="settings-panel__group">
        <legend className="settings-panel__label">{t("settings.budget")}</legend>
        <div className="settings-panel__row">
          <div className="settings-panel__field">
            <label htmlFor="settings-iterations">{t("settings.maxIterations")}</label>
            <input id="settings-iterations" className="settings-panel__control" type="number" min={1} max={settings.ceilings.max_iterations} value={maxIterations} onChange={(e) => setMaxIterations(e.target.value)} />
          </div>
          <div className="settings-panel__field">
            <label htmlFor="settings-calls">{t("settings.maxToolCalls")}</label>
            <input id="settings-calls" className="settings-panel__control" type="number" min={1} max={settings.ceilings.max_tool_calls} value={maxToolCalls} onChange={(e) => setMaxToolCalls(e.target.value)} />
          </div>
        </div>
        {info && <p className="settings-panel__hint">{t("settings.estimate", { cost: ((Number.isFinite(iterations) ? iterations : 0) * info.approx_usd_per_iteration).toFixed(2) })}</p>}
      </fieldset>

      <fieldset className="settings-panel__group">
        <legend className="settings-panel__label">{t("settings.context")}</legend>
        <div className="settings-panel__row">
          <div className="settings-panel__field">
            <label htmlFor="settings-context-turns">{t("settings.maxContextTurns")}</label>
            <input id="settings-context-turns" className="settings-panel__control" type="number" min={1} max={settings.ceilings.max_context_turns} value={maxContextTurns} onChange={(e) => setMaxContextTurns(e.target.value)} />
          </div>
          <div className="settings-panel__field">
            <label htmlFor="settings-context-tokens">{t("settings.maxContextTokens")}</label>
            <input id="settings-context-tokens" className="settings-panel__control" type="number" min={1000} step={1000} max={settings.ceilings.max_context_tokens} value={maxContextTokens} onChange={(e) => setMaxContextTokens(e.target.value)} />
          </div>
        </div>
        <p className="settings-panel__hint">{t("settings.contextHint")}</p>
      </fieldset>

      <fieldset className="settings-panel__group">
        <legend className="settings-panel__label">{t("settings.autonomy")}</legend>
        {(["agentic", "ask"] as const).map((mode) => (
          <label key={mode} className="settings-panel__radio">
            <input type="radio" name="autonomy" checked={autonomy === mode} onChange={() => setAutonomy(mode)} />
            {t(`settings.autonomy.${mode}`)}
          </label>
        ))}
      </fieldset>

      <div className="settings-panel__field">
        <label className="settings-panel__label" htmlFor="settings-detail">{t("settings.detail")}</label>
        <select id="settings-detail" className="settings-panel__control" value={detail} onChange={(e) => setDetail(e.target.value as RuntimeSettings["detail_level"])}>
          {(["basic", "advanced", "developer"] as const).map((d) => (
            <option key={d} value={d}>{t(`settings.detail.${d}`)}</option>
          ))}
        </select>
      </div>

      {customCodeOff && <p className="settings-panel__hint">{t("settings.customCodeOff")}</p>}

      <div className="settings-panel__actions">
        <button type="button" className="settings-panel__button settings-panel__button--primary" onClick={() => void save()}>{t("settings.save")}</button>
        <button type="button" className="settings-panel__button" onClick={() => void test()}>{t("settings.test")}</button>
      </div>
      <div role="status" aria-live="polite">{message}</div>
    </section>
  );
}
