"use client";

import { useEffect, useState } from "react";
import { Calendar, Network, RefreshCw, Share2 } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import NotebookHeader from "@/components/notebooks/NotebookHeader";
import KnowledgeGraphPanel from "@/components/discovery/KnowledgeGraphPanel";
import TimelineAndReliabilityPanel from "@/components/discovery/TimelineAndReliabilityPanel";
import SimilarityMap from "@/components/similarity-map/SimilarityMap";
import { useNotebookPage } from "@/hooks/useNotebookPage";
import { apiFetch } from "@/lib/api";
import type { DiscoveryBundle } from "@/types/discovery";

export default function GraphAndTimelinePage() {
  const { notebookId, user, notebooks, notebook, loading, handleDelete, handleLogout } =
    useNotebookPage();
  const [tab, setTab] = useState<"graph" | "map" | "timeline">("graph");
  const [discovery, setDiscovery] = useState<DiscoveryBundle | null>(null);
  const [busy, setBusy] = useState(false);

  const fetchDiscovery = async (rebuild = false) => {
    setBusy(true);
    try {
      const path = rebuild
        ? `/api/notebooks/${notebookId}/discovery/build`
        : `/api/notebooks/${notebookId}/discovery`;
      const res = await apiFetch<DiscoveryBundle>(path, { method: rebuild ? "POST" : "GET" });
      setDiscovery(res);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (!notebookId) return;
    let active = true;
    apiFetch<DiscoveryBundle>(`/api/notebooks/${notebookId}/discovery`)
      .then((res) => {
        if (active) setDiscovery(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [notebookId]);

  if (loading || !notebook) {
    return (
      <div className="min-h-screen bg-black text-neutral-400 flex items-center justify-center text-sm">
        Loading knowledge graph &amp; timeline...
      </div>
    );
  }

  return (
    <AppShell
      notebooks={notebooks}
      activeNotebookId={notebook.id}
      activeNotebookTitle={notebook.title}
      userEmail={user?.email}
      onDelete={handleDelete}
      onLogout={handleLogout}
    >
      <NotebookHeader
        notebook={notebook}
        sectionTitle="Knowledge Graph, Map & Timeline"
        subtitle="Explore citations, PageRank influence, extracted algorithms/datasets, 2D similarity clusters, and year-by-year trends."
        rightSlot={
          <button
            type="button"
            disabled={busy}
            onClick={() => void fetchDiscovery(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-1.5 text-xs text-neutral-200 hover:border-neutral-600 cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${busy ? "animate-spin" : ""}`} />
            Rebuild Graph
          </button>
        }
      />

      <div className="max-w-6xl w-full mx-auto px-6 py-6 space-y-5">
        <div className="flex flex-wrap gap-2 border-b border-neutral-900 pb-3">
          <button
            type="button"
            onClick={() => setTab("graph")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border cursor-pointer ${
              tab === "graph"
                ? "bg-white text-black border-white"
                : "bg-neutral-950 text-neutral-300 border-neutral-800 hover:border-neutral-600"
            }`}
          >
            <Share2 className="w-3.5 h-3.5" />
            Knowledge &amp; Citation Graph
          </button>
          <button
            type="button"
            onClick={() => setTab("map")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border cursor-pointer ${
              tab === "map"
                ? "bg-white text-black border-white"
                : "bg-neutral-950 text-neutral-300 border-neutral-800 hover:border-neutral-600"
            }`}
          >
            <Network className="w-3.5 h-3.5" />
            2D Similarity Map
          </button>
          <button
            type="button"
            onClick={() => setTab("timeline")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border cursor-pointer ${
              tab === "timeline"
                ? "bg-white text-black border-white"
                : "bg-neutral-950 text-neutral-300 border-neutral-800 hover:border-neutral-600"
            }`}
          >
            <Calendar className="w-3.5 h-3.5" />
            Evolution Timeline &amp; Integrity
          </button>
        </div>

        {tab === "graph" && discovery && <KnowledgeGraphPanel data={discovery} />}
        {tab === "map" && <SimilarityMap data={notebook.similarity_map} />}
        {tab === "timeline" && discovery && <TimelineAndReliabilityPanel data={discovery} />}
      </div>
    </AppShell>
  );
}
