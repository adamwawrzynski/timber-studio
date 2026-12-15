import { Lock } from "lucide-react";
import { Fragment } from "react";
import { t } from "../i18n/t";
import { REDACTED } from "./redact";

/** Text that already went through `redact`: each marker is shown as a padlock with the word "redacted". */
export function RedactedText({ text }: { text: string }) {
  return (
    <>
      {text.split(REDACTED).map((part, i) => (
        <Fragment key={i}>
          {i > 0 && (
            <span className="redacted" aria-label={t("redacted")}>
              <Lock size={12} aria-hidden={true} />
              {t("redacted")}
            </span>
          )}
          {part}
        </Fragment>
      ))}
    </>
  );
}
