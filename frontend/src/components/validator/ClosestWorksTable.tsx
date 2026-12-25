"use client";

import { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronUp, ExternalLink, ShieldAlert } from "lucide-react";
import type { ClosestWork, MatchLabel } from "@/types/notebook";

function MatchPill({ label, value }: { label: string; value: MatchLabel }) {
  const isSame = value === "same";
  return (
    <span
      className={`inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-md border font-medium ${
        isSame
          ? "bg-amber-500/15 border-amber-500/40 text-amber-300"
          : "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
      }`}
    >
      <span className="text-neutral-400">{label}:</span>
      <span className="uppercase">{value}</span>
    </span>
  );
}

function ScopeBadge({ scope }: { scope: string }) {
  const isFull = scope === "full_text";
  return (
    <span
      className={`text-[10px] font-semibold uppercase px-2 py-0.5 rounded-full border ${
        isFull
          ? "bg-sky-500/15 border-sky-500/40 text-sky-300"
          : "bg-neutral-800 border-neutral-700 text-neutral-300"
      }`}
    >
      {isFull ? "Full Text" : "Abstract"}
    </span>
  );
}

export default function ClosestWorksTable({ works }: { works: ClosestWork[] }) {
  const [expandedId, setExpandedId] = useState<string | null>(works[0]?.work_id ?? null);

  if (works.length === 0) {
    return (
      <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-6 text-sm text-neutral-400">
        No candidate works matched yet. Run validation to retrieve and compare works across all 6 sources.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {works.map((w) => {
        const isOpen = expandedId === w.work_id;
        return (
          <div key={w.work_id} className="rounded-xl border border-neutral-800 bg-neutral-950 overflow-hidden">
            <div className="p-4 flex flex-col gap-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="space-y-1 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-bold text-neutral-400">#{w.rank}</span>
                    <span className="text-xs font-semibold text-white">
                      {Math.round(w.similarity_score * 100)}% similarity
                    </span>
                    <ScopeBadge scope={w.source_scope} />
                    {w.verified ? (
                      <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-emerald-400">
                        <CheckCircle2 className="w-3 h-3" /> Verified passage
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-amber-400">
                        <ShieldAlert className="w-3 h-3" /> Unverified
                      </span>
                    )}
                  </div>
                  <h3 className="text-sm font-semibold text-white leading-snug">{w.title}</h3>
                  <p className="text-xs text-neutral-400">
                    {w.authors?.slice(0, 3).join(", ") || "Unknown authors"}
                    {w.year ? ` · ${w.year}` : ""}
                    {w.venue ? ` · ${w.venue}` : ""}
                    {w.source_provider ? ` (${w.source_provider})` : ""}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {w.url && (
                    <a
                      href={w.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="p-1.5 rounded-lg border border-neutral-800 text-neutral-300 hover:text-white hover:border-neutral-600"
                      title="Open paper"
                    >
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() => setExpandedId(isOpen ? null : w.work_id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-neutral-800 text-xs text-neutral-300 hover:text-white hover:border-neutral-600 cursor-pointer"
                  >
                    {isOpen ? "Hide Passage" : "Inspect Passage"}
                    {isOpen ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                <MatchPill label="Problem" value={w.problem_match} />
                <MatchPill label="Method" value={w.method_match} />
                <MatchPill label="Data" value={w.data_match} />
                <MatchPill label="Domain" value={w.domain_match} />
              </div>

              {isOpen && (
                <div className="mt-1 pt-3 border-t border-neutral-800 space-y-3">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
                    <div className="rounded-lg bg-neutral-900/70 p-2.5">
                      <span className="font-semibold text-neutral-300">Problem: </span>
                      <span className="text-neutral-400">{w.problem_rationale}</span>
                    </div>
                    <div className="rounded-lg bg-neutral-900/70 p-2.5">
                      <span className="font-semibold text-neutral-300">Method: </span>
                      <span className="text-neutral-400">{w.method_rationale}</span>
                    </div>
                    <div className="rounded-lg bg-neutral-900/70 p-2.5">
                      <span className="font-semibold text-neutral-300">Data: </span>
                      <span className="text-neutral-400">{w.data_rationale}</span>
                    </div>
                    <div className="rounded-lg bg-neutral-900/70 p-2.5">
                      <span className="font-semibold text-neutral-300">Domain: </span>
                      <span className="text-neutral-400">{w.domain_rationale}</span>
                    </div>
                  </div>

                  <div className="rounded-lg border border-neutral-800 bg-black p-3 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-neutral-400">
                        Exact Source Passage
                      </span>
                      <ScopeBadge scope={w.source_scope} />
                    </div>
                    <blockquote className="text-xs text-neutral-200 leading-relaxed border-l-2 border-white pl-3">
                      {w.cited_quote}
                    </blockquote>
                    {w.cited_passage_full && w.cited_passage_full !== w.cited_quote && (
                      <p className="text-[11px] text-neutral-500 pt-1">{w.cited_passage_full}</p>
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
