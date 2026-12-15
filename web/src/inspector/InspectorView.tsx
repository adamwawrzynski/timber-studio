import { Copy } from "lucide-react";
import { useId, useState } from "react";
import type { RunView } from "../api/types";
import { stepDuration } from "../components/Chat/format";
import { StatusIcon } from "../components/Chat/StatusBadge";
import { t } from "../i18n/t";
import { applyFilter, buildInspector, countNodes, type Filter, type InspectorNode } from "./buildInspector";
import { PanelHeader } from "./PanelHeader";
import { RedactedText } from "./RedactedText";
import { redact, redactString } from "./redact";
import "./inspector.css";

const FILTERS: Filter[] = ["all", "model", "tools", "errors"];
const MAX_LINES = 40;

/** Monospace JSON, redacted first so neither the visible prefix nor the collapsed rest holds a secret. */
function JsonBlock({ title, value }: { title: string; value: unknown }) {
  const [expanded, setExpanded] = useState(false);
  if (value === null || value === undefined) return null;
  const lines = JSON.stringify(redact(value), null, 2).split("\n");
  const long = lines.length > MAX_LINES;
  return (
    <>
      <h4>{title}</h4>
      <pre className="insp-json">
        <RedactedText text={(long && !expanded ? lines.slice(0, MAX_LINES) : lines).join("\n")} />
      </pre>
      {long && (
        <button type="button" className="pv-btn" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>
          {t(expanded ? "inspector.showLess" : "inspector.showMore")}
        </button>
      )}
    </>
  );
}

function Detail({ node }: { node: InspectorNode | undefined }) {
  return (
    <section className="insp-detail" aria-label={t("inspector.detail")}>
      {!node ? (
        <p>{t("inspector.pick")}</p>
      ) : (
        <>
          <h3>
            <RedactedText text={redactString(node.label)} />
          </h3>
          <p>
            <code>{redactString(node.id)}</code>{" "}
            <button type="button" className="pv-btn" onClick={() => void navigator.clipboard.writeText(redactString(node.id))}>
              <Copy size={14} aria-hidden={true} />
              {t("inspector.copyId")}
            </button>
          </p>
          {node.status && <StatusIcon status={node.status} />}
          {node.durationMs !== null && <p>{stepDuration(node.durationMs)}</p>}
          <JsonBlock title={t("drawer.input")} value={node.input} />
          <JsonBlock title={t("drawer.output")} value={node.output} />
          {node.error && (
            <>
              <h4>{t("drawer.error")}</h4>
              <pre className="insp-json">
                <RedactedText text={redactString(node.error)} />
              </pre>
            </>
          )}
        </>
      )}
    </section>
  );
}

function Tree({ nodes, selected, onSelect }: { nodes: InspectorNode[]; selected: string | null; onSelect: (id: string) => void }) {
  return (
    <ul className="insp-tree">
      {nodes.map((n) => (
        <li key={`${n.kind}-${n.id}`}>
          <button type="button" className="insp-node" aria-current={selected === n.id ? "true" : undefined} onClick={() => onSelect(n.id)}>
            {n.status && <StatusIcon status={n.status} />}
            <span>
              <RedactedText text={redactString(n.label)} />
            </span>
            {n.durationMs !== null && <span className="insp-node__ms">{stepDuration(n.durationMs)}</span>}
          </button>
          {n.children.length > 0 && <Tree nodes={n.children} selected={selected} onSelect={onSelect} />}
        </li>
      ))}
    </ul>
  );
}

function Totals({ run }: { run: RunView }) {
  if (!run.usage) return <p>{t("inspector.inProgress")}</p>;
  const rows = [
    ["inspector.inputTokens", run.usage.input_tokens],
    ["inspector.outputTokens", run.usage.output_tokens],
    ["inspector.iterations", run.usage.iterations],
    ["inspector.toolCalls", run.usage.tool_calls],
  ] as const;
  return (
    <section aria-label={t("inspector.totals")}>
      <dl className="insp-totals">
        {rows.map(([key, n]) => (
          <div key={key}>
            <dt>{t(key)}</dt>
            <dd>{n}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

/** Developer view of one run: event tree, detail, filters and totals. */
export function InspectorView({ run, onBack, opener, initialStepId = null }: { run: RunView; onBack: () => void; opener?: HTMLElement | null; initialStepId?: string | null }) {
  const titleId = useId();
  const [filter, setFilter] = useState<Filter>("all");
  const [selected, setSelected] = useState<string | null>(initialStepId);
  const all = buildInspector(run.events);
  const shown = applyFilter(all, filter);
  const count = countNodes(shown);
  const selectedNode = [...countable(all)].find((n) => n.id === selected);
  return (
    <section className="pv-panel" aria-labelledby={titleId}>
      <PanelHeader titleId={titleId} title={t("inspector.title")} onBack={onBack} opener={opener} />
      <Totals run={run} />
      <div role="group" aria-label={t("inspector.filters")} className="insp-filters">
        {FILTERS.map((f) => (
          <button key={f} type="button" className="pv-btn" aria-pressed={filter === f} onClick={() => setFilter(f)}>
            {t(`inspector.filter.${f}`)}
          </button>
        ))}
      </div>
      <p role="status">{t(count === 1 ? "inspector.count.one" : "inspector.count", { n: count })}</p>
      <div className="insp-body">
        <Tree nodes={shown} selected={selected} onSelect={setSelected} />
        <Detail node={selectedNode} />
      </div>
    </section>
  );
}

function* countable(nodes: InspectorNode[]): Generator<InspectorNode> {
  for (const n of nodes) {
    yield n;
    yield* countable(n.children);
  }
}
