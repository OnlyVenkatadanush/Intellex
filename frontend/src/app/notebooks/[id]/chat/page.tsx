"use client";

import AppShell from "@/components/layout/AppShell";
import NotebookHeader from "@/components/notebooks/NotebookHeader";
import PdfSourcesPanel from "@/components/pdfs/PdfSourcesPanel";
import NotebookChat from "@/components/chat/NotebookChat";
import { useNotebookPage } from "@/hooks/useNotebookPage";

export default function CitedChatPage() {
  const { user, notebooks, notebook, loading, loadAll, handleDelete, handleLogout } =
    useNotebookPage();

  if (loading || !notebook) {
    return (
      <div className="min-h-screen bg-black text-neutral-400 flex items-center justify-center text-sm">
        Loading cited PDF chat studio...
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
        sectionTitle="Cited PDF Chat"
        subtitle="Upload PDFs, toggle active sources, and ask questions backed by Pinecone RAG retrieval & inline [1], [2] citations."
      />

      <div className="max-w-6xl w-full mx-auto px-6 py-6 grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-4 space-y-4">
          <PdfSourcesPanel
            notebookId={notebook.id}
            pdfs={notebook.pdfs}
            onChange={loadAll}
          />
          <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-1.5">
            <p className="text-xs font-semibold text-white">Active Retrieval Scope</p>
            <p className="text-xs text-neutral-400 leading-relaxed">
              Retrieving across{" "}
              <span className="text-white font-medium">
                {notebook.pdfs.filter((p) => p.selected).length}
              </span>{" "}
              selected PDF(s) and{" "}
              <span className="text-white font-medium">{notebook.closest_works.length}</span>{" "}
              validated scholarly works.
            </p>
          </div>
        </div>

        <div className="lg:col-span-8">
          <NotebookChat
            notebookId={notebook.id}
            initialMessages={notebook.chat_messages}
          />
        </div>
      </div>
    </AppShell>
  );
}
