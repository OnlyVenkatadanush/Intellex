"use client";

import { useMemo, useState } from "react";
import { Network } from "lucide-react";
import type { DiscoveryBundle, GraphNode } from "@/types/discovery";

const TYPE_COLORS: Record<GraphNode["type"], string> = {
  paper: "#ffffff",
  author: "#38bdf8",
  algorithm: "#34d399",
  dataset: "#fbbf24",
  metric: "#c084fc",
};

export default function KnowledgeGraphPanel({ data }: { data: DiscoveryBundle }) {
  const [filterType, setFilterType] = useState<string>("ALL");
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(
    data.knowledge_graph.nodes[0] ?? null
  );

  const visibleNodes = useMemo(() => {
    const all = data.knowledge_graph.nodes;
    if (filterType === "ALL") return all.slice(0, 42);
    return all.filter((n) => n.type === filterType || n.type === "paper").slice(0, 42);
  }, [data.knowledge_graph.nodes, filterType]);

  const positioned = useMemo(() => {
    const cx = 340;
    const cy = 200;
    const papers = visibleNodes.filter((n) => n.type === "paper");
    const others = visibleNodes.filter((n) => n.type !== "paper");

    const map = new Map<string, { x: number; y: number; node: GraphNode }>();
    papers.forEach((n, idx) => {
      const angle = (2 * Math.PI * idx) / Math.max(1, papers.length);
      const r = papers.length === 1 ? 0 : 88;
      map.set(n.id, { x: cx + r * Math.cos(angle), y: cy + r * Math.sin(angle), node: n });
    });
    others.forEach((n, idx) => {
      const angle = (2 * Math.PI * idx) / Math.max(1, others.length);
      const r = 168;
      map.set(n.id, { x: cx + r * Math.cos(angle), y: cy + r * Math.sin(angle), node: n });
    });
    return map;
  }, [visibleNodes]);

  const visibleEdges = useMemo(() => {
    return data.knowledge_graph.edges.filter(
      (e) => positioned.has(e.source) && positioned.has(e.target)
    );
  }, [data.knowledge_graph.edges, positioned]);

  if (data.knowledge_graph.nodes.length === 0) {
    return (
      <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-6 text-xs text-neutral-400">
        No graph entities yet. Run validation on this notebook first.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
      <div className="lg:col-span-8 rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-semibold text-white">
            <Network className="w-4 h-4 text-emerald-400" />
            Research Knowledge &amp; Citation Graph ({visibleNodes.length} nodes)
          </div>
          <div className="flex flex-wrap gap-1.5">
            {(["ALL", "paper", "algorithm", "dataset", "metric", "author"] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setFilterType(t)}
                className={`px-2 py-1 rounded text-[10px] font-medium border cursor-pointer ${
                  filterType === t
                    ? "bg-white text-black border-white"
                    : "bg-neutral-900 text-neutral-400 border-neutral-800"
                }`}
              >
                {t}
              </button>
            ))}
          </div>
        </div>

        <svg viewBox="0 0 680 400" className="w-full h-[360px] rounded-lg bg-black border border-neutral-900">
          {visibleEdges.map((e, i) => {
            const s = positioned.get(e.source);
            const t = positioned.get(e.target);
            if (!s || !t) return null;
            return (
              <line
                key={i}
                x1={s.x}
                y1={s.y}
                x2={t.x}
                y2={t.y}
                stroke={e.relation === "cites" ? "#34d399" : "#262626"}
                strokeWidth={e.relation === "cites" ? 1.6 : 1}
                strokeDasharray={e.relation === "cites" ? undefined : "3 3"}
              />
            );
          })}
          {Array.from(positioned.values()).map(({ x, y, node }) => {
            const isSel = selectedNode?.id === node.id;
            return (
              <g
                key={node.id}
                onClick={() => setSelectedNode(node)}
                className="cursor-pointer"
              >
                <circle
                  cx={x}
                  cy={y}
                  r={node.type === "paper" ? 9 : 6}
                  fill={node.is_retracted ? "#ef4444" : TYPE_COLORS[node.type]}
                  stroke={isSel ? "#10b981" : "#000000"}
                  strokeWidth={isSel ? 2.5 : 1}
                />
                <text
                  x={x + 11}
                  y={y + 3}
                  fontSize="9"
                  fill="#d4d4d4"
                  className="select-none"
                >
                  {node.label.slice(0, 22)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      <div className="lg:col-span-4 space-y-4">
        <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-2">
          <p className="text-[11px] uppercase tracking-wider text-neutral-500 font-semibold">
            Node Inspector
          </p>
          {selectedNode ? (
            <div className="space-y-2 text-xs">
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 rounded bg-neutral-900 border border-neutral-800 text-[10px] uppercase text-emerald-300">
                  {selectedNode.type}
                </span>
                {selectedNode.year && <span className="text-neutral-500">{selectedNode.year}</span>}
              </div>
              <p className="font-semibold text-white">{selectedNode.label}</p>
              {typeof selectedNode.influence_score === "number" && (
                <p className="text-neutral-400">
                  PageRank Influence: <span className="text-white">{selectedNode.influence_score}</span>
                  {typeof selectedNode.cited_by_count === "number" && (
                    <> · Citations: <span className="text-white">{selectedNode.cited_by_count}</span></>
                  )}
                </p>
              )}
              {selectedNode.quote && (
                <blockquote className="rounded-lg bg-neutral-900 border border-neutral-800 p-2.5 text-[11px] text-neutral-300 italic">
                  &ldquo;{selectedNode.quote}&rdquo;
                </blockquote>
              )}
            </div>
          ) : (
            <p className="text-xs text-neutral-500">Click any node in the graph to inspect details.</p>
          )}
        </div>

        <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-2">
          <p className="text-[11px] uppercase tracking-wider text-neutral-500 font-semibold">
            Influential Works (PageRank)
          </p>
          <div className="space-y-1.5 max-h-48 overflow-y-auto">
            {data.citation_network.influential_works.slice(0, 6).map((w) => (
              <div key={w.id} className="text-xs border-b border-neutral-900 pb-1.5">
                <p className="text-neutral-200 line-clamp-1">{w.label}</p>
                <p className="text-[10px] text-neutral-500">
                  Influence {w.influence_score ?? 0} · Cited {w.cited_by_count ?? 0}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
