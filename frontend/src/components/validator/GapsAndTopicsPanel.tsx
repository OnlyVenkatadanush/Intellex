"use client";

import { AlertCircle, CheckCircle2, Compass, Lightbulb } from "lucide-react";
import type { ClosestWork, RefinedTopic, ResearchGap } from "@/types/notebook";

interface Props {
  noCloseMatch: boolean;
  reportSummary?: string | null;
  gaps: ResearchGap[];
  topics: RefinedTopic[];
  works: ClosestWork[];
}

export default function GapsAndTopicsPanel({
  noCloseMatch,
  reportSummary,
  gaps,
  topics,
  works,
}: Props) {
  const workMap = new Map(works.map((w) => [w.work_id, w]));

  return (
    <div className="space-y-5">
      {reportSummary && (
        <div
          className={`rounded-xl border p-4 text-sm ${
            noCloseMatch
              ? "bg-amber-500/10 border-amber-500/40 text-amber-200"
              : "bg-neutral-950 border-neutral-800 text-neutral-200"
          }`}
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            <p className="leading-relaxed">{reportSummary}</p>
          </div>
        </div>
      )}

      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <Compass className="w-4 h-4 text-sky-400" />
          <h3 className="text-sm font-semibold text-white">Identified Research Gaps</h3>
        </div>
        {gaps.length === 0 ? (
          <p className="text-xs text-neutral-500">No gaps synthesized yet.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {gaps.map((g) => (
              <div key={g.id} className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="text-xs font-semibold text-white">{g.title}</h4>
                  {g.verified && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />}
                </div>
                <p className="text-xs text-neutral-300 leading-relaxed">{g.description}</p>
                {g.cited_quote && (
                  <p className="text-[11px] text-neutral-400 border-l-2 border-neutral-700 pl-2">
                    [{g.source_scope === "full_text" ? "Full Text" : "Abstract"}] &ldquo;{g.cited_quote}&rdquo;
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <Lightbulb className="w-4 h-4 text-emerald-400" />
          <h3 className="text-sm font-semibold text-white">3 Refined Research Topics</h3>
        </div>
        <div className="grid grid-cols-1 gap-3">
          {topics.map((t) => (
            <div key={t.id} className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <h4 className="text-sm font-semibold text-white">
                  {t.rank}. {t.title}
                </h4>
                {t.source_scope && (
                  <span className="text-[10px] uppercase px-2 py-0.5 rounded-full bg-neutral-900 border border-neutral-700 text-neutral-300">
                    {t.source_scope === "full_text" ? "Full Text" : "Abstract"}
                  </span>
                )}
              </div>
              <p className="text-xs text-neutral-200 leading-relaxed">
                <span className="font-semibold text-neutral-400">Hypothesis: </span>
                {t.hypothesis}
              </p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
                <div className="rounded-lg bg-neutral-900 p-2.5 text-neutral-300">
                  <span className="font-semibold text-white">Method Delta: </span>
                  {t.method_delta}
                </div>
                <div className="rounded-lg bg-neutral-900 p-2.5 text-neutral-300">
                  <span className="font-semibold text-white">Data Plan: </span>
                  {t.data_plan}
                </div>
              </div>
              {t.supporting_work_ids?.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {t.supporting_work_ids.map((wid) => {
                    const paper = workMap.get(wid);
                    if (!paper) return null;
                    return (
                      <a
                        key={wid}
                        href={paper.url || "#"}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-[11px] px-2 py-0.5 rounded-md bg-neutral-900 border border-neutral-800 text-sky-300 hover:border-sky-500"
                      >
                        {paper.title.slice(0, 56)}
                      </a>
                    );
                  })}
                </div>
              )}
              {t.cited_quote && (
                <p className="text-[11px] text-neutral-400 border-l-2 border-neutral-700 pl-2">
                  &ldquo;{t.cited_quote}&rdquo;
                </p>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
