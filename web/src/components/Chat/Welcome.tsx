import { t } from "../../i18n/t";

const EXAMPLES = ["welcome.example.1", "welcome.example.2", "welcome.example.3"];

/** Empty-chat guidance: what the assistant can do in this version, with prompts that only fill the composer. */
export function Welcome({ onPick }: { onPick: (text: string) => void }) {
  return (
    <section className="welcome" aria-label={t("welcome.label")}>
      <p className="welcome__lead">{t("welcome.lead")}</p>
      <p className="welcome__scope">{t("welcome.scope")}</p>
      <p className="welcome__try">{t("welcome.try")}</p>
      <ul className="welcome__examples">
        {EXAMPLES.map((key) => (
          <li key={key}>
            <button type="button" className="welcome__chip" onClick={() => onPick(t(key))}>
              {t(key)}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
