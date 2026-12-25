"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { hierarchy, tree } from "d3-hierarchy";
import { Maximize2, Minimize2, Network, RotateCcw, ScatterChart, ZoomIn, ZoomOut } from "lucide-react";
import type { SimilarityMapData, SimilarityTreeNode } from "@/types/notebook";

const NODE_W = 196;
const NODE_H = 44;
const ROOT_W = 224;
const ROOT_H = 52;
const LEVEL_SEP = 260;
const NODE_SEP = 60;
const PADDING = 56;

interface AnnotatedNode extends SimilarityTreeNode {
  _id: string;
  _hasChildren: boolean;
  children: AnnotatedNode[];
}

function annotate(node: SimilarityTreeNode, path = "0"): AnnotatedNode {
  const kids = node.children || [];
  return {
    ...node,
    _id: path,
    _hasChildren: kids.length > 0,
    children: kids.map((c, idx) => annotate(c, `${path}-${idx}`)),
  };
}

function prune(node: AnnotatedNode, collapsed: Set<string>): AnnotatedNode {
  if (collapsed.has(node._id)) {
    return { ...node, children: [] };
  }
  return { ...node, children: node.children.map((c) => prune(c, collapsed)) };
}

function truncate(str: string, max: number): string {
  if (!str) return "";
  return str.length > max ? `${str.slice(0, max - 1)}…` : str;
}

function nodeColors(nodeType: string, depth: number) {
  if (depth === 0 || nodeType === "idea") return { fill: "#ffffff", stroke: "#ffffff", text: "#000000" };
  if (nodeType === "paper") return { fill: "#0f172a", stroke: "#38bdf8", text: "#f8fafc" };
  if (nodeType === "gap") return { fill: "#1c1917", stroke: "#f59e0b", text: "#fef3c7" };
  if (nodeType === "topic") return { fill: "#064e3b", stroke: "#10b981", text: "#ecfdf5" };
  return { fill: "#171717", stroke: "#525252", text: "#e5e5e5" };
}

export default function SimilarityMap({ data }: { data: SimilarityMapData }) {
  const [view, setView] = useState<"tree" | "scatter">("tree");
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const [zoom, setZoom] = useState(0.8);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [selectedNode, setSelectedNode] = useState<SimilarityTreeNode | null>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [isDragging, setIsDragging] = useState(false);

  const dragRef = useRef<{ sx: number; sy: number; ox: number; oy: number } | null>(null);
  const canvasRef = useRef<HTMLDivElement | null>(null);
  const wrapRef = useRef<HTMLDivElement | null>(null);

  const rootTree: SimilarityTreeNode = useMemo(
    () => data?.tree || { label: "Research Idea", node_type: "idea", children: [] },
    [data]
  );

  const annotated = useMemo(() => annotate(rootTree), [rootTree]);

  const { nodes, links, svgW, svgH, offX, offY } = useMemo(() => {
    const visible = prune(annotated, collapsed);
    const root = hierarchy(visible);
    tree<AnnotatedNode>().nodeSize([NODE_SEP, LEVEL_SEP])(root);
    const descs = root.descendants();
    const lnks = root.links();

    const xs = descs.map((n) => n.x ?? 0);
    const ys = descs.map((n) => n.y ?? 0);
    const minX = Math.min(...xs, 0);
    const maxX = Math.max(...xs, 0);
    const minY = Math.min(...ys, 0);
    const maxY = Math.max(...ys, 0);

    const ox = PADDING + ROOT_W / 2 - minY;
    const oy = PADDING + ROOT_H / 2 - minX;
    return {
      nodes: descs,
      links: lnks,
      svgW: Math.max(640, maxY - minY + ROOT_W + PADDING * 2),
      svgH: Math.max(420, maxX - minX + ROOT_H + PADDING * 2),
      offX: ox,
      offY: oy,
    };
  }, [annotated, collapsed]);

  const toggleNode = useCallback((id: string) => {
    setCollapsed((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }, []);

  useEffect(() => {
    const handler = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener("fullscreenchange", handler);
    return () => document.removeEventListener("fullscreenchange", handler);
  }, []);

  useEffect(() => {
    const el = canvasRef.current;
    if (!el || view !== "tree") return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const delta = e.deltaY < 0 ? 0.08 : -0.08;
      setZoom((z) => Math.min(2.5, Math.max(0.25, Number((z + delta).toFixed(2)))));
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [view]);

  const scatter = data?.scatter || [];

  return (
    <div ref={wrapRef} className="rounded-xl border border-neutral-800 bg-neutral-950 overflow-hidden flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 border-b border-neutral-800">
        <div>
          <h3 className="text-sm font-semibold text-white">Idea Similarity Map</h3>
          <p className="text-[11px] text-neutral-400">
            Click nodes to inspect passages or collapse branches · Drag to pan · Scroll to zoom
          </p>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setView("tree")}
            className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium border cursor-pointer ${
              view === "tree"
                ? "bg-white text-black border-white"
                : "bg-neutral-900 text-neutral-300 border-neutral-800"
            }`}
          >
            <Network className="w-3.5 h-3.5" /> Tree Map
          </button>
          <button
            type="button"
            onClick={() => setView("scatter")}
            className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium border cursor-pointer ${
              view === "scatter"
                ? "bg-white text-black border-white"
                : "bg-neutral-900 text-neutral-300 border-neutral-800"
            }`}
          >
            <ScatterChart className="w-3.5 h-3.5" /> 2D Projection
          </button>
          {view === "tree" && (
            <>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(0.25, Number((z - 0.1).toFixed(2))))}
                className="p-1.5 rounded-lg text-neutral-400 hover:text-white hover:bg-neutral-900 cursor-pointer"
                title="Zoom out"
              >
                <ZoomOut className="w-4 h-4" />
              </button>
              <span className="text-[11px] text-neutral-400 w-10 text-center tabular-nums">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(2.5, Number((z + 0.1).toFixed(2))))}
                className="p-1.5 rounded-lg text-neutral-400 hover:text-white hover:bg-neutral-900 cursor-pointer"
                title="Zoom in"
              >
                <ZoomIn className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => {
                  setZoom(0.8);
                  setPan({ x: 0, y: 0 });
                }}
                className="p-1.5 rounded-lg text-neutral-400 hover:text-white hover:bg-neutral-900 cursor-pointer"
                title="Reset view"
              >
                <RotateCcw className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => {
                  if (!isFullscreen) wrapRef.current?.requestFullscreen();
                  else document.exitFullscreen();
                }}
                className="p-1.5 rounded-lg text-neutral-400 hover:text-white hover:bg-neutral-900 cursor-pointer"
                title="Fullscreen"
              >
                {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
              </button>
            </>
          )}
        </div>
      </div>

      {view === "tree" ? (
        <div className="relative flex flex-col lg:flex-row">
          <div
            ref={canvasRef}
            className={`flex-1 h-[480px] overflow-hidden relative bg-black select-none ${isDragging ? "cursor-grabbing" : "cursor-grab"}`}
            onMouseDown={(e) => {
              dragRef.current = { sx: e.clientX, sy: e.clientY, ox: pan.x, oy: pan.y };
              setIsDragging(true);
            }}
            onMouseMove={(e) => {
              if (!dragRef.current) return;
              setPan({
                x: dragRef.current.ox + e.clientX - dragRef.current.sx,
                y: dragRef.current.oy + e.clientY - dragRef.current.sy,
              });
            }}
            onMouseUp={() => {
              dragRef.current = null;
              setIsDragging(false);
            }}
            onMouseLeave={() => {
              dragRef.current = null;
              setIsDragging(false);
            }}
          >
            <div
              className="w-full h-full flex items-center justify-center"
              style={{
                transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                transformOrigin: "center center",
              }}
            >
              <svg width={svgW} height={svgH} className="overflow-visible">
                <g>
                  {links.map((lnk) => {
                    const sw = lnk.source.depth === 0 ? ROOT_W : NODE_W;
                    const sx = (lnk.source.y ?? 0) + offX + sw / 2;
                    const sy = (lnk.source.x ?? 0) + offY;
                    const tx = (lnk.target.y ?? 0) + offX - NODE_W / 2;
                    const ty = (lnk.target.x ?? 0) + offY;
                    const mx = (sx + tx) / 2;
                    const c = nodeColors(lnk.target.data.node_type, lnk.target.depth);
                    return (
                      <path
                        key={`${lnk.source.data._id}-${lnk.target.data._id}`}
                        d={`M${sx},${sy} C${mx},${sy} ${mx},${ty} ${tx},${ty}`}
                        fill="none"
                        stroke={c.stroke}
                        strokeOpacity={0.45}
                        strokeWidth={1.75}
                      />
                    );
                  })}
                </g>
                <g>
                  {nodes.map((node) => {
                    const isRoot = node.depth === 0;
                    const nw = isRoot ? ROOT_W : NODE_W;
                    const nh = isRoot ? ROOT_H : NODE_H;
                    const cx = (node.y ?? 0) + offX;
                    const cy = (node.x ?? 0) + offY;
                    const c = nodeColors(node.data.node_type, node.depth);
                    const hasKids = node.data._hasChildren;
                    const isCollapsed = collapsed.has(node.data._id);
                    return (
                      <g
                        key={node.data._id}
                        style={{ cursor: "pointer" }}
                        onClick={(e) => {
                          e.stopPropagation();
                          setSelectedNode(node.data);
                          if (hasKids) toggleNode(node.data._id);
                        }}
                      >
                        <rect
                          x={cx - nw / 2}
                          y={cy - nh / 2}
                          width={nw}
                          height={nh}
                          rx={10}
                          fill={c.fill}
                          stroke={c.stroke}
                          strokeWidth={isRoot ? 2 : 1.5}
                        />
                        <text
                          x={cx}
                          y={cy}
                          textAnchor="middle"
                          dominantBaseline="central"
                          fontSize={isRoot ? 12 : 11}
                          fontWeight={isRoot ? 700 : 500}
                          fill={c.text}
                          style={{ pointerEvents: "none" }}
                        >
                          {truncate(node.data.label, isRoot ? 28 : 25)}
                        </text>
                        {hasKids && (
                          <g transform={`translate(${cx + nw / 2 - 2}, ${cy - nh / 2 + 2})`}>
                            <circle r={9} fill={c.stroke} />
                            <text
                              textAnchor="middle"
                              dominantBaseline="central"
                              fontSize={12}
                              fontWeight={700}
                              fill={isRoot ? "#000" : "#000"}
                            >
                              {isCollapsed ? "+" : "−"}
                            </text>
                          </g>
                        )}
                      </g>
                    );
                  })}
                </g>
              </svg>
            </div>
          </div>

          {selectedNode && (
            <div className="w-full lg:w-72 border-t lg:border-t-0 lg:border-l border-neutral-800 bg-neutral-950 p-4 space-y-2.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-[10px] uppercase tracking-wider font-semibold text-neutral-400">
                  {selectedNode.node_type}
                </span>
                {typeof selectedNode.similarity === "number" && (
                  <span className="text-sky-300 font-semibold">{selectedNode.similarity}% match</span>
                )}
              </div>
              <p className="text-sm font-semibold text-white">{selectedNode.label}</p>
              {selectedNode.fields && (
                <div className="flex flex-wrap gap-1">
                  {Object.entries(selectedNode.fields).map(([k, v]) => (
                    <span
                      key={k}
                      className={`px-1.5 py-0.5 rounded text-[10px] border ${
                        v === "same"
                          ? "bg-amber-500/15 border-amber-500/40 text-amber-300"
                          : "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                      }`}
                    >
                      {k}: {v}
                    </span>
                  ))}
                </div>
              )}
              {selectedNode.cited_quote && (
                <p className="text-neutral-300 border-l-2 border-neutral-700 pl-2 leading-relaxed">
                  [{selectedNode.source_scope === "full_text" ? "Full Text" : "Abstract"}] &ldquo;
                  {selectedNode.cited_quote}&rdquo;
                </p>
              )}
              {selectedNode.description && <p className="text-neutral-300">{selectedNode.description}</p>}
              {selectedNode.hypothesis && <p className="text-neutral-300">{selectedNode.hypothesis}</p>}
              {selectedNode.url && (
                <a
                  href={selectedNode.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-block text-sky-400 underline"
                >
                  Open source ↗
                </a>
              )}
            </div>
          )}
        </div>
      ) : (
        <div className="p-4 bg-black">
          {scatter.length === 0 ? (
            <p className="text-xs text-neutral-500 py-8 text-center">No 2D projection coordinates available yet.</p>
          ) : (
            <svg viewBox="-120 -120 240 240" className="w-full h-[420px] rounded-lg border border-neutral-900 bg-neutral-950">
              <line x1="-110" y1="0" x2="110" y2="0" stroke="#262626" strokeDasharray="3 3" />
              <line x1="0" y1="-110" x2="0" y2="110" stroke="#262626" strokeDasharray="3 3" />
              {scatter.map((pt) => {
                const px = pt.x * 90;
                const py = -pt.y * 90;
                return (
                  <g key={pt.id}>
                    <circle
                      cx={px}
                      cy={py}
                      r={pt.is_idea ? 7 : 5}
                      fill={pt.is_idea ? "#ffffff" : "#38bdf8"}
                      fillOpacity={pt.is_idea ? 1 : 0.85}
                    />
                    <text x={px + 7} y={py + 3} fontSize="5.5" fill={pt.is_idea ? "#ffffff" : "#a3a3a3"}>
                      {truncate(pt.title, 26)}
                    </text>
                  </g>
                );
              })}
            </svg>
          )}
        </div>
      )}
    </div>
  );
}
