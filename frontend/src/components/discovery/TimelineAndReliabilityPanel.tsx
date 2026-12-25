"use client";

import { AlertTriangle, Calendar, ShieldCheck, TrendingDown, TrendingUp } from "lucide-react";
import type { DiscoveryBundle } from "@/types/discovery";

export default function TimelineAndReliabilityPanel({ data }: { data: DiscoveryBundle }) {
  const maxCount = Math.max(1, ...data.timeline.buckets.map((b) => b.paper_count));

  return (
    <div className="space-y-5">
      {data.retraction_alerts.length > 0 && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 space-y-2">
          <div className="flex items-center gap-2 text-xs font-semibold text-red-300">
            <AlertTriangle className="w-4 h-4" />
            Retraction Alerts ({data.retraction_alerts.length})
          </div>
          {data.retraction_alerts.map((r) => (
            <p key={r.work_id} className="text-xs text-red-200">
              {r.title} ({r.year}) — {r.alert}
            </p>
          ))}
        </div>
      )}

      <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Calendar className="w-4 h-4 text-sky-400" />
            Research Evolution Timeline
          </div>
          <span className="text-[11px] text-neutral-400">{data.timeline.disclaimer}</span>
        </div>

        <div className="flex flex-wrap gap-3 text-xs">
          <div className="flex items-center gap-1.5 text-emerald-300">
            <TrendingUp className="w-3.5 h-3.5" />
            Emerging:
            <span className="text-neutral-200">
              {data.timeline.emerging_approaches.join(", ") || "Insufficient multi-year spread"}
            </span>
          </div>
          <div className="flex items-center gap-1.5 text-amber-300">
            <TrendingDown className="w-3.5 h-3.5" />
            Declining:
            <span className="text-neutral-200">
              {data.timeline.declining_approaches.join(", ") || "None detected"}
            </span>
          </div>
        </div>

        <div className="space-y-2.5">
          {data.timeline.buckets.map((b) => (
            <div key={b.year} className="grid grid-cols-12 items-center gap-3 text-xs">
              <span className="col-span-2 sm:col-span-1 font-mono text-neutral-300">{b.year}</span>
              <div className="col-span-5 sm:col-span-4 bg-neutral-900 rounded-full h-2.5 overflow-hidden">
                <div
                  className="bg-emerald-400 h-full rounded-full"
                  style={{ width: `${Math.round((b.paper_count / maxCount) * 100)}%` }}
                />
              </div>
              <span className="col-span-5 sm:col-span-7 text-neutral-400 truncate">
                {b.paper_count} paper(s) · {b.top_methods.join(", ") || b.sample_titles[0] || ""}
              </span>
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <ShieldCheck className="w-4 h-4 text-emerald-400" />
          Source Reliability Assessment ({data.reliability_report.length} papers)
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-neutral-800 text-neutral-400">
                <th className="py-2 pr-3">Paper</th>
                <th className="py-2 pr-3">Venue / Status</th>
                <th className="py-2 pr-3">Citations</th>
                <th className="py-2 pr-3">Completeness</th>
                <th className="py-2">Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-900">
              {data.reliability_report.map((r) => (
                <tr key={r.work_id} className="text-neutral-300">
                  <td className="py-2 pr-3 max-w-xs truncate font-medium text-white">{r.title}</td>
                  <td className="py-2 pr-3 text-neutral-400">
                    {r.venue} ({r.peer_review_status})
                  </td>
                  <td className="py-2 pr-3">{r.cited_by_count}</td>
                  <td className="py-2 pr-3">{Math.round(r.metadata_completeness * 100)}%</td>
                  <td className="py-2 font-semibold text-emerald-300">
                    {r.is_retracted ? "RETRACTED (0.0)" : r.reliability_score}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
