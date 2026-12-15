import { CircleCheck, CircleQuestionMark, OctagonX, Pause, Play, SkipBack, SkipForward } from "lucide-react";
import { type ComponentType, useEffect, useState } from "react";
import type { AssemblyStep, Part } from "../api/types";
import { t } from "../i18n/t";
import type { AssemblyView } from "./useAssemblyView";
import "./assembly.css";

const PLAY_MS = 1500;

// One shape + a text label + a tone per status; colour is never the only carrier (reuses the `status--*` tones of the verdict pill).
const LOOK: Record<AssemblyStep["status"], { Icon: ComponentType<{ size?: number; "aria-hidden"?: boolean }>; tone: string }> = {
  clear: { Icon: CircleCheck, tone: "pass" },
  blocked: { Icon: OctagonX, tone: "fail" },
  inconclusive: { Icon: CircleQuestionMark, tone: "inconclusive" },
};

function StatusIcon({ status, size = 16 }: { status: AssemblyStep["status"]; size?: number }) {
  const { Icon } = LOOK[status];
  return <Icon size={size} aria-hidden={true} />;
}

function Status({ status }: { status: AssemblyStep["status"] }) {
  return (
    <span className={`status status--${LOOK[status].tone}`}>
      <StatusIcon status={status} />
      <span>{t(`assembly.status.${status}`)}</span>
    </span>
  );
}

const sideOf = (direction: number[]) => {
  const axis = direction.findIndex((c) => c !== 0);
  const retreat = -(direction[axis] ?? 0); // the side it comes from is opposite its motion
  return axis === 1 ? (retreat > 0 ? "up" : "down") : `${"xz"[axis === 0 ? 0 : 1]}${retreat > 0 ? "pos" : "neg"}`;
};

function StepCard({ step, part }: { step: AssemblyStep; part: Part | undefined }) {
  const outcome =
    step.index === 0 ? t("assembly.result.first")
    : step.status === "clear" ? t("assembly.result.clear", { n: step.samples ?? 0 })
    : step.status === "blocked" ? t("assembly.result.blocked", { id: step.blocked_by ?? "?" })
    : t("assembly.result.inconclusive");
  return (
    <div className="assembly-card" aria-live="polite">
      <p className="assembly-card__title">
        <code>{step.part_id}</code> {part?.name}
      </p>
      {step.direction && <p>{t("assembly.from", { side: t(`assembly.side.${sideOf(step.direction)}`) })}</p>}
      <p>
        {t("assembly.joints")}: {step.joint_ids.join(", ") || t("assembly.none")}
      </p>
      <p>
        {t("assembly.tools")}: {step.tools.map((x) => t(`assembly.tool.${x}`)).join(", ") || t("assembly.none")}
      </p>
      <p>
        <Status status={step.status} /> {outcome}
      </p>
      {step.status === "inconclusive" && step.reason && <p className="assembly-card__reason">{t(`assembly.reason.${step.reason}`)}</p>}
    </div>
  );
}

/** Scrubber and step card laid over the viewport (screen 20); the view's scene tells the viewport what to draw. */
export function AssemblyDock({ view, parts }: { view: AssemblyView; parts: Part[] }) {
  const { steps, failed, index, select } = view;
  const [playing, setPlaying] = useState(false);
  const last = (steps?.length ?? 1) - 1;
  const running = playing && index < last;

  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(() => select(index + 1), PLAY_MS);
    return () => clearTimeout(timer);
  }, [running, index, select]);

  return (
    <section className="assembly-dock" aria-label={t("assembly.dock")}>
      {failed && <p role="alert">{t("assembly.error")}</p>}
      {!failed && steps === null && <p role="status">{t("assembly.loading")}</p>}
      {steps?.length === 0 && <p>{t("assembly.empty")}</p>}
      {steps && steps.length > 0 && (
        <>
          <div className="assembly-dock__bar">
            <button type="button" aria-label={t("assembly.prev")} disabled={index === 0} onClick={() => select(index - 1)}>
              <SkipBack size={16} aria-hidden={true} />
            </button>
            <button type="button" aria-label={t(running ? "assembly.pause" : "assembly.play")} aria-pressed={running} disabled={index >= last && !running} onClick={() => setPlaying(!running)}>
              {running ? <Pause size={16} aria-hidden={true} /> : <Play size={16} aria-hidden={true} />}
            </button>
            <button type="button" aria-label={t("assembly.next")} disabled={index >= last} onClick={() => select(index + 1)}>
              <SkipForward size={16} aria-hidden={true} />
            </button>
            <span>{t("assembly.step", { n: index + 1, m: steps.length })}</span>
          </div>
          <ol className="assembly-dock__steps" aria-label={t("assembly.steps")}>
            {steps.map((s) => (
              <li key={s.index}>
                <button
                  type="button"
                  aria-current={s.index === index ? "step" : undefined}
                  aria-label={t("assembly.marker", { n: s.index + 1, part: s.part_id, status: t(`assembly.status.${s.status}`) })}
                  onClick={() => select(s.index)}
                >
                  <StatusIcon status={s.status} size={14} />
                  <span>{s.index + 1}</span>
                </button>
              </li>
            ))}
          </ol>
          <StepCard step={steps[index]!} part={parts.find((p) => p.id === steps[index]!.part_id)} />
        </>
      )}
    </section>
  );
}
