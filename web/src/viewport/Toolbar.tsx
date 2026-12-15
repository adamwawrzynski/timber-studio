import { Hand, Maximize, MousePointer2, Orbit, Ruler } from "lucide-react";
import type { ComponentType } from "react";
import { t } from "../i18n/t";
import type { Tool } from "./cameraMath";

const TOOLS: { tool: Tool; Icon: ComponentType<{ size?: number; "aria-hidden"?: boolean }> }[] = [
  { tool: "select", Icon: MousePointer2 },
  { tool: "orbit", Icon: Orbit },
  { tool: "pan", Icon: Hand },
];

/** Floating tools: Select / Orbit / Pan (exclusive), Fit (an action), Measure (exclusive). */
export function Toolbar({ tool, onTool, onFit }: { tool: Tool; onTool: (tool: Tool) => void; onFit: () => void }) {
  const toggle = (id: Tool, Icon: (typeof TOOLS)[number]["Icon"]) => (
    <button key={id} type="button" className="vp-button" aria-label={t(`tool.${id}`)} title={t(`tool.${id}`)} aria-pressed={tool === id} onClick={() => onTool(id)}>
      <Icon size={20} aria-hidden={true} />
    </button>
  );
  return (
    <div role="toolbar" aria-label={t("viewport.toolsLabel")} className="vp-toolbar">
      {TOOLS.map(({ tool: id, Icon }) => toggle(id, Icon))}
      <button type="button" className="vp-button" aria-label={t("tool.fit")} title={t("tool.fit")} onClick={onFit}>
        <Maximize size={20} aria-hidden={true} />
      </button>
      {toggle("measure", Ruler)}
    </div>
  );
}
