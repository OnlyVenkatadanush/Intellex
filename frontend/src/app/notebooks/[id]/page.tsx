"use client";

import Link from "next/link";
import { ArrowRight, BookOpen, FlaskConical, MessageSquare, Network, PenTool } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import NotebookHeader from "@/components/notebooks/NotebookHeader";
import IdeaSpecEditor from "@/components/notebooks/IdeaSpecEditor";
import LivePipelineTracker from "@/components/validator/LivePipelineTracker";
import { useNotebookPage } from "@/hooks/useNotebookPage";
import { apiFetch } from "@/lib/api";
import type { IdeaSpec, NotebookDetail } from "@/types/notebook";

export default function NotebookOverviewPage() {
  const {
    notebookId,
    user,
    notebooks,
    notebook,
    setNotebook,
    loading,
    streamAbortRef,
    handleDelete,
    handleLogout,
  } = useNotebookPage();

  const handleSaveSpec = async (updated: { title: string } & IdeaSpec) => {
    const res = await apiFetch<NotebookDetail>(`/api/notebooks/${notebookId}/idea`, {
      method: "PATCH",
      body: JSON.stringify(updated),
    });
    setNotebook(res);
  };

  const handleValidate = async () => {
    streamAbortRef.current?.abort();
    streamAbortRef.current = null;
    await apiFetch(`/api/notebooks/${notebookId}/validate`, { method: "POST" });
    setNotebook((prev) => (prev ? { ...prev, status: "QUEUED", events: [] } : prev));
  };

  if (loading || !notebook) {
    return (
      <div className="min-h-screen bg-black text-neutral-400 flex items-center justify-center text-sm">
        Loading research notebook...
      </div>
    );
  }

  const quickLinks = [
    { href: `/notebooks/${notebook.id}/literature`, title: "Literature & Matrix", stat: `${notebook.closest_works.length} works`, icon: BookOpen },
    { href: `/notebooks/${notebook.id}/graph`, title: "Knowledge Graph & Map", stat: "Citations & Timeline", icon: Network },
    { href: `/notebooks/${notebook.id}/methodology`, title: "Gaps & Methodology", stat: `${notebook.gaps.length} gaps`, icon: FlaskConical },
    { href: `/notebooks/${notebook.id}/chat`, title: "Cited PDF Chat", stat: `${notebook.pdfs.length} PDFs`, icon: MessageSquare },
    { href: `/notebooks/${notebook.id}/studio`, title: "Writing & Synthesis", stat: "Reviews & BibTeX", icon: PenTool },
  ];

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
        sectionTitle="Idea & Validation"
        subtitle="Refine your 4-field specification (Problem, Method, Data, Domain) and run the 9-node validation pipeline."
      />

      <div className="max-w-6xl w-full mx-auto px-6 py-6 space-y-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {quickLinks.map((q) => {
            const Icon = q.icon;
            return (
              <Link
                key={q.href}
                href={q.href}
                className="rounded-xl border border-neutral-800 bg-neutral-950 p-3.5 hover:border-neutral-600 transition-colors flex flex-col justify-between gap-2"
              >
                <div className="flex items-center justify-between text-neutral-400">
                  <Icon className="w-4 h-4 text-emerald-400" />
                  <ArrowRight className="w-3.5 h-3.5" />
                </div>
                <div>
                  <p className="text-xs font-semibold text-white">{q.title}</p>
                  <p className="text-[11px] text-neutral-400">{q.stat}</p>
                </div>
              </Link>
            );
          })}
        </div>

        <IdeaSpecEditor
          key={`${notebook.id}-${notebook.idea_spec.problem}-${notebook.idea_spec.method}-${notebook.idea_spec.data}-${notebook.idea_spec.domain}`}
          title={notebook.title}
          spec={notebook.idea_spec}
          status={notebook.status}
          onSave={handleSaveSpec}
          onValidate={handleValidate}
        />

        <LivePipelineTracker
          status={notebook.status}
          events={notebook.events}
          sourceHealth={notebook.source_health}
        />

        <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-1.5">
          <p className="text-xs font-semibold text-white">Original Raw Idea</p>
          <p className="text-xs text-neutral-400 leading-relaxed">{notebook.raw_idea}</p>
        </div>
      </div>
    </AppShell>
  );
}
