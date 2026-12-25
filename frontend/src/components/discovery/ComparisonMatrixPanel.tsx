"use client";

import { useMemo, useState } from "react";
import { CheckCircle2, Search, Table2 } from "lucide-react";
import type { ComparisonMatrixRow } from "@/types/discovery";

export default function ComparisonMatrixPanel({ rows }: { rows: ComparisonMatrixRow[] }) {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter(
      (r) =>
        r.title.toLowerCase().includes(q) ||
        r.algorithms.value.toLowerCase().includes(q) ||
        r.dataset_and_size.value.toLowerCase().includes(q) ||
        r.findings.value.toLowerCase().includes(q)
    );
  }, [rows, query]);

  if (rows.length === 0) {
    return (
      <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-6 text-xs text-neutral-400">
        No comparison matrix available yet. Run validation first.
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <Table2 className="w-4 h-4 text-emerald-400" />
          Multi-Paper Comparison Matrix ({filtered.length} works)
        </div>
        <div className="relative">
          <Search className="w-3.5 h-3.5 text-neutral-500 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter by method, dataset, title..."
            className="rounded-lg bg-neutral-900 border border-neutral-800 pl-8 pr-3 py-1.5 text-xs text-white focus:outline-none focus:border-neutral-600"
          />
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="border-b border-neutral-800 text-neutral-400">
              <th className="py-2.5 pr-3 min-w-[200px]">Paper</th>
              <th className="py-2.5 pr-3 min-w-[160px]">Objective</th>
              <th className="py-2.5 pr-3 min-w-[150px]">Algorithms / Method</th>
              <th className="py-2.5 pr-3 min-w-[140px]">Dataset &amp; Size</th>
              <th className="py-2.5 pr-3 min-w-[120px]">Metrics</th>
              <th className="py-2.5 pr-3 min-w-[170px]">Findings</th>
              <th className="py-2.5 min-w-[160px]">Limitations</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-900">
            {filtered.map((r) => (
              <tr key={r.work_id} className="align-top text-neutral-300">
                <td className="py-3 pr-3">
                  <p className="font-semibold text-white line-clamp-2">{r.title}</p>
                  <p className="text-[10px] text-neutral-500 mt-0.5">
                    {r.year} · {r.venue} · Rel {r.reliability_score}
                  </p>
                </td>
                <td className="py-3 pr-3 text-neutral-300">{r.objective.value}</td>
                <td className="py-3 pr-3">
                  <p className="text-emerald-300">{r.algorithms.value}</p>
                  {r.method.value !== r.algorithms.value && (
                    <p className="text-[11px] text-neutral-400 mt-0.5 line-clamp-2">{r.method.value}</p>
                  )}
                </td>
                <td className="py-3 pr-3">{r.dataset_and_size.value}</td>
                <td className="py-3 pr-3">{r.metrics.value}</td>
                <td className="py-3 pr-3">
                  <div className="flex items-start gap-1">
                    {r.findings.verified && (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                    )}
                    <span>{r.findings.value}</span>
                  </div>
                </td>
                <td className="py-3 text-neutral-400">{r.limitations.value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
