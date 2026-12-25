"use client";

import { useState } from "react";
import { BookOpen, Compass, FileText, MessageSquare, Network } from "lucide-react";
import IdeaSpecEditor from "@/components/notebooks/IdeaSpecEditor";
import LivePipelineTracker from "@/components/validator/LivePipelineTracker";
import ClosestWorksTable from "@/components/validator/ClosestWorksTable";
import GapsAndTopicsPanel from "@/components/validator/GapsAndTopicsPanel";
import SimilarityMap from "@/components/similarity-map/SimilarityMap";
import PdfSourcesPanel from "@/components/pdfs/PdfSourcesPanel";
import NotebookChat from "@/components/chat/NotebookChat";
import type { IdeaSpec, NotebookDetail } from "@/types/notebook";

type TabId = "works" | "map" | "gaps" | "chat";

interface Props {
  notebook: NotebookDetail;
  isDemo?: boolean;
  onRefresh: () => Promise<void>;
  onSaveSpec?: (updated: { title: string } & IdeaSpec) => Promise<void>;
  onValidate?: () => Promise<void>;
}

export default function NotebookWorkspace({
  notebook,
  isDemo = false,
  onRefresh,
  onSaveSpec,
  onValidate,
}: Props) {
  const [tab, setTab] = useState<TabId>("works");

  const tabs: { id: TabId; label: string; icon: React.ReactNode }[] = [
    { id: "works", label: `10 Closest Works (${notebook.closest_works.length})`, icon: <BookOpen className="w-3.5 h-3.5" /> },
    { id: "map", label: "Similarity Map", icon: <Network className="w-3.5 h-3.5" /> },
    { id: "gaps", label: "Gaps & 3 Refined Topics", icon: <Compass className="w-3.5 h-3.5" /> },
    { id: "chat", label: "Cited Chat", icon: <MessageSquare className="w-3.5 h-3.5" /> },
  ];

  return (
    <div className="space-y-5">
      <IdeaSpecEditor
        key={`${notebook.id}-${notebook.idea_spec.problem}-${notebook.idea_spec.method}-${notebook.idea_spec.data}-${notebook.idea_spec.domain}`}
        title={notebook.title}
        spec={notebook.idea_spec}
        status={notebook.status}
        readOnly={isDemo}
        onSave={onSaveSpec}
        onValidate={onValidate}
      />

      <LivePipelineTracker
        status={notebook.status}
        events={notebook.events}
        sourceHealth={notebook.source_health}
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-8 space-y-4">
          <div className="flex flex-wrap gap-2 border-b border-neutral-800 pb-3">
            {tabs.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border cursor-pointer ${
                  tab === t.id
                    ? "bg-white text-black border-white"
                    : "bg-neutral-950 text-neutral-300 border-neutral-800 hover:border-neutral-600"
                }`}
              >
                {t.icon}
                {t.label}
              </button>
            ))}
          </div>

          {tab === "works" && <ClosestWorksTable works={notebook.closest_works} />}
          {tab === "map" && <SimilarityMap data={notebook.similarity_map} />}
          {tab === "gaps" && (
            <GapsAndTopicsPanel
              noCloseMatch={notebook.no_close_match}
              reportSummary={notebook.report_summary}
              gaps={notebook.gaps}
              topics={notebook.refined_topics}
              works={notebook.closest_works}
            />
          )}
          {tab === "chat" && (
            <NotebookChat
              notebookId={notebook.id}
              initialMessages={notebook.chat_messages}
              isDemo={isDemo}
            />
          )}
        </div>

        <div className="xl:col-span-4 space-y-4">
          <PdfSourcesPanel
            notebookId={notebook.id}
            pdfs={notebook.pdfs}
            readOnly={isDemo}
            onChange={onRefresh}
          />
          <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-2">
            <div className="flex items-center gap-2 text-xs font-semibold text-white">
              <FileText className="w-3.5 h-3.5 text-neutral-400" />
              Raw Idea Submission
            </div>
            <p className="text-xs text-neutral-400 leading-relaxed">{notebook.raw_idea}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
