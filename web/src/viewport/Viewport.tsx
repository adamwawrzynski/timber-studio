import { Grid, OrbitControls } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { useEffect } from "react";
import type { Part } from "../api/types";
import { t } from "../i18n/t";
import { useReducedMotion } from "../state/useReducedMotion";
import { PartsScene } from "./PartsScene";
import { SelectionCard } from "./SelectionCard";
import { sceneTheme } from "./sceneTheme";
import { useRevisionTransition } from "./useRevisionTransition";
import "./viewport.css";

interface Props {
  parts: Part[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onClear: () => void;
  /** The last revision fetch failed; the previous parts stay displayed. */
  revisionError: boolean;
  /** "Ask about this" on the selection card; the button is hidden when absent. */
  onAsk?: () => void;
  /** Lock / Unlock on the selection card; the button is hidden when absent. */
  onToggleLock?: (partId: string, locked: boolean) => void;
}

export function ViewportControls({ reducedMotion }: { reducedMotion: boolean }) {
  return <OrbitControls makeDefault enableDamping={!reducedMotion} autoRotate={false} />;
}

function Ticker({ onTick }: { onTick: (deltaMs: number) => void }) {
  useFrame((_, delta) => onTick(delta * 1000));
  return null;
}

export function Viewport({ parts, selectedId, onSelect, onClear, revisionError, onAsk, onToggleLock }: Props) {
  const reducedMotion = useReducedMotion();
  const { to, from, progress, tick } = useRevisionTransition(parts, reducedMotion);
  const selected = to.find((p) => p.id === selectedId) ?? null;

  useEffect(() => {
    if (selectedId === null) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClear();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [selectedId, onClear]);

  return (
    <section className="viewport">
      <div className="viewport__canvas" role="img" aria-label={t("viewport.canvasLabel", { n: to.length })}>
        <Canvas camera={{ position: [1.6, 1.2, 2.2], fov: 45 }} gl={{ alpha: true }}>
          <ambientLight intensity={0.8} />
          <directionalLight position={[3, 5, 2]} intensity={1.1} />
          <Grid
            args={[10, 10]}
            cellColor={sceneTheme.grid}
            sectionColor={sceneTheme.gridSection}
            fadeDistance={12}
            infiniteGrid
          />
          <PartsScene parts={to} selectedId={selectedId} onSelect={onSelect} onClear={onClear} opacity={progress} />
          {from && (
            <>
              <PartsScene
                parts={from}
                selectedId={null}
                onSelect={onSelect}
                onClear={onClear}
                opacity={1 - progress}
                interactive={false}
              />
              <Ticker onTick={tick} />
            </>
          )}
          <ViewportControls reducedMotion={reducedMotion} />
        </Canvas>
      </div>
      <div className="viewport__selection" aria-live="polite">
        {selected && <SelectionCard part={selected} onClear={onClear} onAsk={onAsk} onToggleLock={onToggleLock && ((locked) => onToggleLock(selected.id, locked))} />}
      </div>
      {to.length === 0 && <p className="viewport__empty">{t("viewport.empty")}</p>}
      {revisionError && (
        <p role="alert" className="viewport__alert">
          {t("viewport.revisionError")}
        </p>
      )}
      <p className="viewport__hint">{t("viewport.hint")}</p>
    </section>
  );
}
