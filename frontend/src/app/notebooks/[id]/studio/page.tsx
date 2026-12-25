"use client";

import AppShell from "@/components/layout/AppShell";
import NotebookHeader from "@/components/notebooks/NotebookHeader";
import ResearchStudioPanel from "@/components/studio/ResearchStudioPanel";
import { useNotebookPage } from "@/hooks/useNotebookPage";

export default function WritingStudioPage() {
  const { user, notebooks, notebook, loading, handleDelete, handleLogout } =
    useNotebookPage();

  if (loading || !notebook) {
    return (
      <div className="min-h-screen bg-black text-neutral-400 flex items-center justify-center text-sm">
        Loading writing &amp; synthesis studio...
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
        sectionTitle="Writing & Synthesis Studio"
        subtitle="Detect cross-paper conflicts, browse smart annotations, generate cited literature reviews, verify drafts, and export BibTeX/IEEE/APA."
      />

      <div className="max-w-6xl w-full mx-auto px-6 py-6">
        <ResearchStudioPanel notebookId={notebook.id} />
      </div>
    </AppShell>
  );
}
