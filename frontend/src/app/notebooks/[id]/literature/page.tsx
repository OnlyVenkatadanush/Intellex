"use client";

import { useEffect, useState } from "react";
import { BookOpen, RefreshCw, Table2 } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import NotebookHeader from "@/components/notebooks/NotebookHeader";
import ClosestWorksTable from "@/components/validator/ClosestWorksTable";
import ComparisonMatrixPanel from "@/components/discovery/ComparisonMatrixPanel";
import { useNotebookPage } from "@/hooks/useNotebookPage";
import { apiFetch } from "@/lib/api";
import type { DiscoveryBundle } from "@/types/discovery";

export default function LiteraturePage() {
  const { notebookId, user, notebooks, notebook, loading, handleDelete, handleLogout } =
    useNotebookPage();
  const [tab, setTab] = useState<"closest" | "matrix">("closest");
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
        Loading literature &amp; comparison matrix...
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
        sectionTitle="Literature & Comparison Matrix"
        subtitle="Compare the 10 closest works on Problem, Method, Data & Domain, or inspect the 20-paper SciSpace-style matrix."
        rightSlot={
          <button
            type="button"
            disabled={busy}
            onClick={() => void fetchDiscovery(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-1.5 text-xs text-neutral-200 hover:border-neutral-600 cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${busy ? "animate-spin" : ""}`} />
            Refresh Metadata
          </button>
        }
      />

      <div className="max-w-6xl w-full mx-auto px-6 py-6 space-y-5">
        <div className="flex flex-wrap gap-2 border-b border-neutral-900 pb-3">
          <button
            type="button"
            onClick={() => setTab("closest")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border cursor-pointer ${
              tab === "closest"
                ? "bg-white text-black border-white"
                : "bg-neutral-950 text-neutral-300 border-neutral-800 hover:border-neutral-600"
            }`}
          >
            <BookOpen className="w-3.5 h-3.5" />
            10 Closest Works ({notebook.closest_works.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("matrix")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border cursor-pointer ${
              tab === "matrix"
                ? "bg-white text-black border-white"
                : "bg-neutral-950 text-neutral-300 border-neutral-800 hover:border-neutral-600"
            }`}
          >
            <Table2 className="w-3.5 h-3.5" />
            20-Paper Comparison Matrix ({discovery?.comparison_matrix.length ?? 0})
          </button>
        </div>

        {tab === "closest" && <ClosestWorksTable works={notebook.closest_works} />}
        {tab === "matrix" && (
          <ComparisonMatrixPanel rows={discovery?.comparison_matrix ?? []} />
        )}
      </div>
    </AppShell>
  );
}
