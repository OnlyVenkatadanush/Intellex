"use client";

import { useEffect, useState } from "react";
import { Compass, FlaskConical } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import NotebookHeader from "@/components/notebooks/NotebookHeader";
import GapsAndTopicsPanel from "@/components/validator/GapsAndTopicsPanel";
import MethodologyAndNoveltyPanel from "@/components/discovery/MethodologyAndNoveltyPanel";
import { useNotebookPage } from "@/hooks/useNotebookPage";
import { apiFetch } from "@/lib/api";
import type { MethodologyBundle } from "@/types/studio";

export default function MethodologyPage() {
  const { notebookId, user, notebooks, notebook, loading, handleDelete, handleLogout } =
    useNotebookPage();
  const [tab, setTab] = useState<"topics" | "assistant">("topics");
  const [methodology, setMethodology] = useState<MethodologyBundle | null>(null);

  useEffect(() => {
    if (!notebookId) return;
    apiFetch<MethodologyBundle>(`/api/notebooks/${notebookId}/methodology`)
      .then(setMethodology)
      .catch(() => {});
  }, [notebookId]);

  if (loading || !notebook) {
    return (
      <div className="min-h-screen bg-black text-neutral-400 flex items-center justify-center text-sm">
        Loading gaps &amp; methodology assistant...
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
        sectionTitle="Gaps, Novelty & Methodology"
        subtitle="Inspect verified research gaps, 3 refined topic directions, component novelty, methodology critic, and reproducibility audits."
      />

      <div className="max-w-6xl w-full mx-auto px-6 py-6 space-y-5">
        <div className="flex flex-wrap gap-2 border-b border-neutral-900 pb-3">
          <button
            type="button"
            onClick={() => setTab("topics")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border cursor-pointer ${
              tab === "topics"
                ? "bg-white text-black border-white"
                : "bg-neutral-950 text-neutral-300 border-neutral-800 hover:border-neutral-600"
            }`}
          >
            <Compass className="w-3.5 h-3.5" />
            Gaps &amp; 3 Refined Topics
          </button>
          <button
            type="button"
            onClick={() => setTab("assistant")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border cursor-pointer ${
              tab === "assistant"
                ? "bg-white text-black border-white"
                : "bg-neutral-950 text-neutral-300 border-neutral-800 hover:border-neutral-600"
            }`}
          >
            <FlaskConical className="w-3.5 h-3.5" />
            Gap Scoring, Novelty &amp; Critic
          </button>
        </div>

        {tab === "topics" && (
          <GapsAndTopicsPanel
            noCloseMatch={notebook.no_close_match}
            reportSummary={notebook.report_summary}
            gaps={notebook.gaps}
            topics={notebook.refined_topics}
            works={notebook.closest_works}
          />
        )}
        {tab === "assistant" && methodology && <MethodologyAndNoveltyPanel data={methodology} />}
      </div>
    </AppShell>
  );
}
