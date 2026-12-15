import { Grid, OrbitControls } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { type RefObject, useEffect, useMemo, useRef, useState } from "react";
import type { Part, Vec3 } from "../api/types";
import { t } from "../i18n/t";
import { useReducedMotion } from "../state/useReducedMotion";
import { CameraRig, type RigApi } from "./CameraRig";
import { mouseButtonsFor, type Tool, type ViewName } from "./cameraMath";
import { addOffsets, explodeOffsets } from "./explode";
import type { OverlayPart } from "../history/overlay";
import { DiffScene } from "./DiffScene";
import { ghostsFor, PreviewScene } from "./PreviewScene";
import { Dimensions } from "./Dimensions";
import { distanceMm, partGapMm } from "./measure";
import { ExplodeSlider } from "./ExplodeSlider";
import { OpacitySlider } from "./OpacitySlider";
import { ModelLayer, type SceneLayer } from "./ModelLayer";
import { SelectionCard } from "./SelectionCard";
import { sceneTheme } from "./sceneTheme";
import { ShortcutsHelp } from "./ShortcutsHelp";
import { ALWAYS_ON, isTypingTarget, shortcutAction, type ShortcutAction } from "./shortcuts";
import { Toolbar } from "./Toolbar";
import type { LoadModel } from "./useRevisionModel";
import { useRevisionTransition } from "./useRevisionTransition";
import { useShortcutsPref } from "./useShortcutsPref";
import { ViewControls, ZOOM_IN, ZOOM_OUT } from "./ViewControls";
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
  /** Where the displayed revision's GLB lives; without them the viewport draws boxes only. */
  projectId?: string | null;
  revisionNumber?: number | null;
  /** Test seam: replaces the real GLB fetch. */
  loadModel?: LoadModel;
  /** Test seam: where the in-canvas camera rig publishes its API. */
  rig?: RefObject<RigApi | null>;
  /** Parts panel toggle (Phase 5.1); hidden when absent. */
  onTogglePartsList?: () => void;
  /** Parts the app hides (parts panel eye toggle); the GLB still holds them, so the scene needs the ids too. */
  alsoHidden?: ReadonlySet<string>;
  /** Lock / Unlock a part (the new state is passed); the selection-card button and the `L` shortcut exist only when this is supplied. */
  onToggleLock?: (partId: string, locked: boolean) => void;
  /** Bumped by the app (top-bar menu "Shortcuts") to open the shortcuts help. */
  helpRequest?: number;
  /** History compare: draws these parts (diff outlines) instead of the model; null/absent = the normal view. */
  diffOverlay?: OverlayPart[] | null;
  /** Extra displacement in mm per part id, added to the explode offsets (the Assembly tab slides the moving part with it). */
  extraOffsetsMm?: Record<string, Vec3>;
  /** Ghost parts of an open agent question (never part of the revision); hidden under the diff overlay. */
  preview?: Part[];
}

export function ViewportControls({ reducedMotion, tool = "select" }: { reducedMotion: boolean; tool?: Tool }) {
  return <OrbitControls makeDefault enableDamping={!reducedMotion} autoRotate={false} mouseButtons={mouseButtonsFor(tool)} />;
}

function Ticker({ onTick }: { onTick: (deltaMs: number) => void }) {
  useFrame((_, delta) => onTick(delta * 1000));
  return null;
}

const ORBIT_STEP = 0.15; // radians per arrow press
const PAN_STEP = 0.1; // fraction of the camera distance
const FOV = 45;

export function Viewport({ parts, selectedId, onSelect, onClear, revisionError, onAsk, projectId, revisionNumber, loadModel, rig, onTogglePartsList, alsoHidden, onToggleLock, helpRequest = 0, diffOverlay, preview, extraOffsetsMm }: Props) {
  const reducedMotion = useReducedMotion();
  const ghosts = ghostsFor(preview, diffOverlay);
  const layer = useMemo<SceneLayer>(() => ({ parts, projectId, revisionNumber }), [parts, projectId, revisionNumber]);
  const { to: toLayer, from: fromLayer, progress, tick } = useRevisionTransition(layer, reducedMotion);
  const to = toLayer.parts;
  const selected = to.find((p) => p.id === selectedId) ?? null;

  const ownRig = useRef<RigApi | null>(null);
  const rigRef = rig ?? ownRig;
  const [tool, setTool] = useState<Tool>("select");
  const [wireframe, setWireframe] = useState(false);
  const [explode, setExplode] = useState(0);
  const [modelOpacity, setModelOpacity] = useState(1);
  const [isolatedId, setIsolatedId] = useState<string | null>(null);
  const [hiddenIds, setHiddenIds] = useState<ReadonlySet<string>>(new Set());
  const [helpOpen, setHelpOpen] = useState(false);
  const [seenHelpRequest, setSeenHelpRequest] = useState(helpRequest);
  if (seenHelpRequest !== helpRequest) {
    setSeenHelpRequest(helpRequest);
    setHelpOpen(true);
  }
  const [shortcutsOn, setShortcutsOn] = useShortcutsPref();
  const [points, setPoints] = useState<Vec3[]>([]);
  const [gap, setGap] = useState<{ a: string; b: string } | null>(null);

  if (isolatedId !== null && selectedId !== isolatedId) setIsolatedId(null); // isolation ends with the selection

  const hidden = useMemo<ReadonlySet<string>>(
    () => (isolatedId ? new Set(to.filter((p) => p.id !== isolatedId).map((p) => p.id)) : alsoHidden?.size ? new Set([...hiddenIds, ...alsoHidden]) : hiddenIds),
    [isolatedId, hiddenIds, alsoHidden, to],
  );
  const offsets = useMemo(() => addOffsets(explodeOffsets(to, explode), extraOffsetsMm), [to, explode, extraOffsetsMm]);
  const visible = to.filter((p) => !hidden.has(p.id));

  const chooseTool = (next: Tool) => {
    setTool(next);
    setPoints([]);
    setGap(null);
  };
  const fit = () => rigRef.current?.fit(selected ? [selected] : visible.length > 0 ? visible : to);
  const view = (name: ViewName) => rigRef.current?.view(name, visible.length > 0 ? visible : to);
  const isolate = () => selected && setIsolatedId(isolatedId === null ? selected.id : null);
  const toggleLock = onToggleLock && selected ? (locked: boolean) => onToggleLock(selected.id, locked) : undefined;
  const focusPart = (id: string) => {
    const part = to.find((p) => p.id === id);
    if (part) rigRef.current?.focus(part);
  };

  // Mouse: clicks select only with the Select tool; Measure takes surface points instead (WEB-FRONTEND-010, 120).
  const onSurfacePoint = tool === "measure" ? (point: Vec3) => setPoints((prev) => (prev.length >= 2 ? [point] : [...prev, point])) : undefined;
  const clickSelect = tool === "select" ? onSelect : () => {};
  const clickClear = tool === "select" ? onClear : () => {};

  // Keyboard: Tab walks the visible parts; in Measure the readout compares the previous and the new part.
  const walk = (step: 1 | -1) => {
    const index = visible.findIndex((p) => p.id === selectedId);
    const next = visible[index === -1 ? (step === 1 ? 0 : visible.length - 1) : index + step];
    if (!next) return false;
    if (tool === "measure" && selectedId) setGap({ a: selectedId, b: next.id });
    onSelect(next.id);
    return true;
  };

  const run = (action: ShortcutAction) => {
    switch (action.type) {
      case "tool": return chooseTool(action.tool);
      case "fit": return fit();
      case "isolate": return isolate();
      case "hide":
        if (selected) {
          setHiddenIds((prev) => new Set(prev).add(selected.id));
          onClear();
        } else setHiddenIds(new Set());
        return;
      case "lock": return toggleLock?.(!selected?.locked);
      case "view": return view(action.view);
      case "help": return setHelpOpen(true);
      case "clear":
        if (helpOpen) setHelpOpen(false);
        else if (points.length > 0 || gap) {
          setPoints([]);
          setGap(null);
        } else if (selectedId !== null) onClear();
    }
  };

  const latest = useRef(run);
  useEffect(() => {
    latest.current = run; // the listeners below are bound once but must call the current closures
  });
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.ctrlKey || event.metaKey || event.altKey || isTypingTarget(event.target)) return;
      const action = shortcutAction(event.key, { hasLock: toggleLock !== undefined });
      if (!action || (!shortcutsOn && !ALWAYS_ON.has(action.type))) return;
      event.preventDefault();
      latest.current(action);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [shortcutsOn, toggleLock !== undefined]); // eslint-disable-line react-hooks/exhaustive-deps -- `latest` always holds the current handler

  // Keyboard equivalents of the pointer gestures, while the viewport itself has focus (not one of its buttons).
  const onRegionKey = (event: KeyboardEvent) => {
    if (event.target !== (event.currentTarget as Element | null) || event.ctrlKey || event.metaKey || event.altKey) return;
    const rigApi = rigRef.current;
    const arrows: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };
    const arrow = arrows[event.key];
    if (arrow && rigApi) {
      event.preventDefault();
      if (event.shiftKey) rigApi.pan(arrow[0] * PAN_STEP, arrow[1] * PAN_STEP);
      else rigApi.orbit(-arrow[0] * ORBIT_STEP || 0, -arrow[1] * ORBIT_STEP || 0); // `|| 0` keeps -0 out
    } else if ((event.key === "+" || event.key === "=") && rigApi) {
      event.preventDefault();
      rigApi.zoom(ZOOM_IN);
    } else if ((event.key === "-" || event.key === "_") && rigApi) {
      event.preventDefault();
      rigApi.zoom(ZOOM_OUT);
    } else if (event.key === "Tab" && walk(event.shiftKey ? -1 : 1)) event.preventDefault(); // past the ends, focus moves on
  };

  const latestRegionKey = useRef(onRegionKey);
  useEffect(() => {
    latestRegionKey.current = onRegionKey;
  });
  const region = useRef<HTMLElement>(null);
  useEffect(() => {
    const el = region.current;
    const handler = (event: KeyboardEvent) => latestRegionKey.current(event);
    el?.addEventListener("keydown", handler);
    return () => el?.removeEventListener("keydown", handler);
  }, []);

  const readout =
    gap && (() => {
      const [a, b] = [to.find((p) => p.id === gap.a), to.find((p) => p.id === gap.b)];
      return a && b ? t("measure.gap", { a: a.id, b: b.id, mm: partGapMm(a, b) }) : null;
    })();
  const measureText = readout ?? (points.length === 2 ? t("measure.distance", { mm: distanceMm(points[0]!, points[1]!) }) : points.length === 1 ? t("measure.pickSecond") : null);

  return (
    // The region takes focus so the keyboard can do everything the mouse can (arrows orbit, Tab walks the parts).
    // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
    <section className="viewport" tabIndex={0} ref={region}>
      <div className="viewport__canvas" role="img" aria-label={t("viewport.canvasLabel", { n: to.length })}>
        <Canvas camera={{ position: [1.6, 1.2, 2.2], fov: FOV }} gl={{ alpha: true }}>
          <ambientLight intensity={0.8} />
          <directionalLight position={[3, 5, 2]} intensity={1.1} />
          <Grid args={[10, 10]} cellColor={sceneTheme.grid} sectionColor={sceneTheme.gridSection} fadeDistance={12} infiniteGrid />
          {diffOverlay && <DiffScene overlay={diffOverlay} />}
          {ghosts.length > 0 && <PreviewScene parts={ghosts} />}
          {!diffOverlay && <ModelLayer
            layer={toLayer}
            loadModel={loadModel}
            selectedId={selectedId}
            onSelect={clickSelect}
            onClear={clickClear}
            opacity={progress * modelOpacity}
            offsetsMm={offsets}
            hiddenIds={hidden}
            wireframe={wireframe}
            onSurfacePoint={onSurfacePoint}
            onFocusPart={focusPart}
          />}
          {selected && !diffOverlay && !hidden.has(selected.id) && <Dimensions part={selected} offsetMm={offsets[selected.id]} />}
          {fromLayer && !diffOverlay && (
            <>
              <ModelLayer layer={fromLayer} loadModel={loadModel} selectedId={null} onSelect={onSelect} onClear={onClear} opacity={(1 - progress) * modelOpacity} interactive={false} />
              <Ticker onTick={tick} />
            </>
          )}
          <ViewportControls reducedMotion={reducedMotion} tool={tool} />
          <CameraRig rigRef={rigRef as React.MutableRefObject<RigApi | null>} />
        </Canvas>
      </div>
      <Toolbar tool={tool} onTool={chooseTool} onFit={fit} />
      <ViewControls onView={view} onZoom={(f) => rigRef.current?.zoom(f)} wireframe={wireframe} onWireframe={() => setWireframe((w) => !w)} onShortcuts={() => setHelpOpen(true)} onTogglePartsList={onTogglePartsList} />
      {to.length > 0 && <OpacitySlider value={modelOpacity} onChange={setModelOpacity} />}
      {to.length > 0 && <ExplodeSlider value={explode} onChange={setExplode} reducedMotion={reducedMotion} />}
      <div className="viewport__selection" aria-live="polite">
        {selected && <SelectionCard part={selected} onClear={onClear} onAsk={onAsk} isolated={isolatedId !== null} onIsolate={isolate} onToggleLock={toggleLock} />}
      </div>
      <div role="status" className="viewport__status">
        {isolatedId && <span>{t("selection.isolated", { id: isolatedId })}</span>}
        {measureText && <span>{measureText}</span>}
      </div>
      {helpOpen && <ShortcutsHelp enabled={shortcutsOn} onEnabled={setShortcutsOn} onClose={() => setHelpOpen(false)} />}
      {to.length === 0 && ghosts.length === 0 && <p className="viewport__empty">{t("viewport.empty")}</p>}
      {revisionError && (
        <p role="alert" className="viewport__alert">
          {t("viewport.revisionError")}
        </p>
      )}
      <p className="viewport__hint">{t("viewport.hint")}</p>
    </section>
  );
}
