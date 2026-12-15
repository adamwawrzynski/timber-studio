// Test-only composition of TopBar + Chat + a viewport stub around useProject (App.tsx in group F mirrors this).
import { fireEvent, waitFor } from "@testing-library/react";
import { useState, useSyncExternalStore } from "react";
import { expect } from "vitest";
import type { AgentEvent, RunView, StepView } from "../../api/types";
import { type ProjectApi, useProject } from "../../state/useProject";
import { StepDrawer } from "../StepDrawer";
import { TopBar } from "../TopBar";
import { Chat } from "./Chat";
import { viewFromEvents } from "./testRunView";
import type { UseRunFeed } from "./types";

/** A controllable stand-in for `useRunStream`: tests push events per run and see what the app asked for. */
export function createFakeFeed() {
  const pushed = new Map<string, AgentEvent[]>();
  const listeners = new Set<() => void>();
  const calls: { runId: string; follow: boolean; initialEvents: AgentEvent[] }[] = [];
  const subscribe = (l: () => void) => {
    listeners.add(l);
    return () => listeners.delete(l);
  };
  const useRunFeed: UseRunFeed = (args) => {
    calls.push(args);
    const version = useSyncExternalStore(subscribe, () => pushed.get(args.runId)?.length ?? 0);
    void version;
    const events = [...args.initialEvents, ...(pushed.get(args.runId) ?? [])];
    return { run: viewFromEvents(args.runId, events), streamStatus: { state: "open" } };
  };
  return {
    useRunFeed,
    calls,
    push(runId: string, ...events: AgentEvent[]) {
      pushed.set(runId, [...(pushed.get(runId) ?? []), ...events]);
      listeners.forEach((l) => l());
    },
  };
}

export function Harness({ api, storage, useRunFeed, openId }: { api: ProjectApi; storage: Pick<Storage, "getItem" | "setItem" | "removeItem">; useRunFeed: UseRunFeed; openId?: string }) {
  const p = useProject(api, storage, openId);
  const [open, setOpen] = useState<{ run: RunView; step: StepView; trigger: HTMLElement } | null>(null);
  return (
    <>
      <TopBar projectName={p.project?.name ?? null} revisionNumber={p.currentRevision?.number ?? null} />
      <Chat
        transcript={p.transcript}
        useRunFeed={useRunFeed}
        onReportRun={p.reportRun}
        onOpenStep={(run, step, trigger) => setOpen({ run, step, trigger })}
        composer={{ onSend: p.send, onStop: p.cancel, sending: p.sending, running: p.running, alert: p.alert }}
      />
      <main>
        <div data-testid="viewport-stub" data-parts={p.currentRevision?.parts.map((x) => x.id).join(",") ?? ""} />
        {open && <StepDrawer step={open.step} events={open.run.events} trigger={open.trigger} onClose={() => setOpen(null)} />}
      </main>
    </>
  );
}

/** Opens every collapsed run container and phase (finished work is collapsed by default). */
export async function expandRuns() {
  await waitFor(() => expect(document.querySelector(".run-block")).not.toBeNull());
  for (let pass = 0; pass < 3; pass++) {
    const closed = Array.from(document.querySelectorAll<HTMLElement>('.run-block button[aria-expanded="false"]'));
    if (closed.length === 0) return;
    for (const b of closed) fireEvent.click(b);
  }
}
