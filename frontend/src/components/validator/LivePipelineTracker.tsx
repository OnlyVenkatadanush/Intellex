"use client";

import { AlertTriangle, CheckCircle2, Loader2 } from "lucide-react";
import type { ExecutionEvent, SourceHealthItem } from "@/types/notebook";

const STAGES = [
  "PLANNING",
  "SEARCHING",
  "DEDUPLICATING",
  "EMBEDDING",
  "RETRIEVING",
  "COMPARING",
  "VERIFYING",
  "REPORTING",
  "COMPLETED",
];

interface Props {
  status: string;
  events: ExecutionEvent[];
  sourceHealth: Record<string, SourceHealthItem>;
}

export default function LivePipelineTracker({ status, events, sourceHealth }: Props) {
  const activeIdx = STAGES.indexOf(status);
  const latestEvent = events[events.length - 1];
  const sourceEntries = Object.entries(sourceHealth || {});

  return (
    <section className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          {status === "COMPLETED" ? (
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          ) : status === "FAILED" ? (
            <AlertTriangle className="w-4 h-4 text-red-400" />
          ) : status !== "DRAFT" && status !== "READY" ? (
            <Loader2 className="w-4 h-4 text-sky-400 animate-spin" />
          ) : null}
          <span className="text-xs font-semibold text-white">Pipeline Stage: {status}</span>
        </div>
        {latestEvent && <span className="text-xs text-neutral-400">{latestEvent.message}</span>}
      </div>

      <div className="grid grid-cols-3 sm:grid-cols-9 gap-1.5">
        {STAGES.map((stage, idx) => {
          const done = status === "COMPLETED" || (activeIdx >= 0 && idx < activeIdx);
          const current = stage === status && status !== "COMPLETED";
          return (
            <div
              key={stage}
              className={`rounded-md px-2 py-1 text-[10px] font-semibold text-center border ${
                done
                  ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-300"
                  : current
                  ? "bg-sky-500/15 border-sky-400 text-sky-300"
                  : "bg-neutral-900 border-neutral-800 text-neutral-500"
              }`}
            >
              {stage}
            </div>
          );
        })}
      </div>

      {sourceEntries.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <span className="text-[11px] text-neutral-500 font-medium">Searched Sources:</span>
          {sourceEntries.map(([name, info]) => {
            const ok = info.status === "ok" && info.count > 0;
            const failed = info.status === "failed";
            return (
              <span
                key={name}
                className={`text-[11px] px-2 py-0.5 rounded-full border ${
                  ok
                    ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                    : failed
                    ? "bg-amber-500/10 border-amber-500/30 text-amber-300"
                    : "bg-neutral-900 border-neutral-800 text-neutral-400"
                }`}
              >
                {name}: {info.count}
              </span>
            );
          })}
        </div>
      )}
    </section>
  );
}
