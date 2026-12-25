"use client";

import { useState } from "react";
import {
  BookOpen,
  Calendar,
  Compass,
  FileText,
  FlaskConical,
  Layers,
  MessageSquare,
  Network,
  PenTool,
  RefreshCw,
  Share2,
  Sparkles,
  Table2,
} from "lucide-react";
import IdeaSpecEditor from "@/components/notebooks/IdeaSpecEditor";
import LivePipelineTracker from "@/components/validator/LivePipelineTracker";
import ClosestWorksTable from "@/components/validator/ClosestWorksTable";
import GapsAndTopicsPanel from "@/components/validator/GapsAndTopicsPanel";
import SimilarityMap from "@/components/similarity-map/SimilarityMap";
import PdfSourcesPanel from "@/components/pdfs/PdfSourcesPanel";
import NotebookChat from "@/components/chat/NotebookChat";
import KnowledgeGraphPanel from "@/components/discovery/KnowledgeGraphPanel";
import TimelineAndReliabilityPanel from "@/components/discovery/TimelineAndReliabilityPanel";
import ComparisonMatrixPanel from "@/components/discovery/ComparisonMatrixPanel";
import MethodologyAndNoveltyPanel from "@/components/discovery/MethodologyAndNoveltyPanel";
import ResearchStudioPanel from "@/components/studio/ResearchStudioPanel";
import { apiFetch } from "@/lib/api";
import type { DiscoveryBundle } from "@/types/discovery";
import type { MethodologyBundle } from "@/types/studio";
import type { IdeaSpec, NotebookDetail } from "@/types/notebook";

export type WorkspaceStage = "idea" | "findings" | "chat" | "studio";
type FindingsTab = "overview" | "works" | "map" | "graph" | "timeline" | "matrix" | "methodology";

interface Props {
  notebook: NotebookDetail;
  isDemo?: boolean;
  initialStage?: WorkspaceStage;
  onRefresh: () => Promise<void>;
  onSaveSpec?: (updated: { title: string } & IdeaSpec) => Promise<void>;
  onValidate?: () => Promise<void>;
}

export default function NotebookWorkspace({
  notebook,
  isDemo = false,
  initialStage,
  onRefresh,
  onSaveSpec,
  onValidate,
}: Props) {
  const defaultStage: WorkspaceStage =
    initialStage ?? (notebook.status === "COMPLETED" && notebook.closest_works.length > 0 ? "findings" : "idea");

  const [stage, setStage] = useState<WorkspaceStage>(defaultStage);
  const [findingsTab, setFindingsTab] = useState<FindingsTab>("overview");
  const [discovery, setDiscovery] = useState<DiscoveryBundle | null>(null);
  const [loadingDiscovery, setLoadingDiscovery] = useState(false);
  const [methodology, setMethodology] = useState<MethodologyBundle | null>(null);
  const [loadingMethodology, setLoadingMethodology] = useState(false);

  const loadDiscovery = async (rebuild = false) => {
    if (isDemo || loadingDiscovery) return;
    setLoadingDiscovery(true);
    try {
      const path = rebuild
        ? `/api/notebooks/${notebook.id}/discovery/build`
        : `/api/notebooks/${notebook.id}/discovery`;
      const res = await apiFetch<DiscoveryBundle>(path, { method: rebuild ? "POST" : "GET" });
      setDiscovery(res);
    } catch {
      // handled gracefully in panel state
    } finally {
      setLoadingDiscovery(false);
    }
  };

  const loadMethodology = async () => {
    if (isDemo || loadingMethodology) return;
    setLoadingMethodology(true);
    try {
      const res = await apiFetch<MethodologyBundle>(`/api/notebooks/${notebook.id}/methodology`);
      setMethodology(res);
    } catch {
      // handled gracefully
    } finally {
      setLoadingMethodology(false);
    }
  };

  const handleSelectFindingsTab = (tabId: FindingsTab) => {
    setFindingsTab(tabId);
    if ((tabId === "graph" || tabId === "timeline" || tabId === "matrix") && !discovery && !isDemo) {
      void loadDiscovery(false);
    }
    if (tabId === "methodology" && !methodology && !isDemo) {
      void loadMethodology();
    }
  };

  const stages: { id: WorkspaceStage; step: string; label: string; badge?: string; icon: React.ReactNode }[] = [
    {
      id: "idea",
      step: "1",
      label: "Idea & Validation",
      badge: notebook.status,
      icon: <Layers className="w-3.5 h-3.5" />,
    },
    {
      id: "findings",
      step: "2",
      label: "All Findings",
      badge: `${notebook.closest_works.length} works`,
      icon: <Sparkles className="w-3.5 h-3.5" />,
    },
    {
      id: "chat",
      step: "3",
      label: "PDFs & Cited Chat",
      badge: `${notebook.pdfs.length} PDFs`,
      icon: <MessageSquare className="w-3.5 h-3.5" />,
    },
    ...(isDemo
      ? []
      : [
          {
            id: "studio" as const,
            step: "4",
            label: "Writing & Synthesis",
            icon: <PenTool className="w-3.5 h-3.5" />,
          },
        ]),
  ];

  const findingsTabs: { id: FindingsTab; label: string; icon: React.ReactNode }[] = [
    {
      id: "overview",
      label: `Gaps (${notebook.gaps.length}) & 3 Refined Topics`,
      icon: <Compass className="w-3.5 h-3.5" />,
    },
    {
      id: "works",
      label: `10 Closest Works (${notebook.closest_works.length})`,
      icon: <BookOpen className="w-3.5 h-3.5" />,
    },
    {
      id: "map",
      label: "Similarity Map",
      icon: <Network className="w-3.5 h-3.5" />,
    },
    ...(isDemo
      ? []
      : [
          {
            id: "graph" as const,
            label: "Knowledge Graph",
            icon: <Share2 className="w-3.5 h-3.5" />,
          },
          {
            id: "timeline" as const,
            label: "Timeline & Integrity",
            icon: <Calendar className="w-3.5 h-3.5" />,
          },
          {
            id: "matrix" as const,
            label: "Comparison Matrix",
            icon: <Table2 className="w-3.5 h-3.5" />,
          },
          {
            id: "methodology" as const,
            label: "Methodology & Novelty",
            icon: <FlaskConical className="w-3.5 h-3.5" />,
          },
        ]),
  ];

  const handleValidateClick = async () => {
    if (!onValidate) return;
    setStage("idea");
    await onValidate();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-neutral-800 bg-neutral-950 p-2">
        <div className="flex flex-wrap gap-2">
          {stages.map((s) => {
            const active = stage === s.id;
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => setStage(s.id)}
                className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold transition-colors cursor-pointer ${
                  active
                    ? "bg-white text-black"
                    : "bg-neutral-900/70 text-neutral-300 hover:bg-neutral-900 hover:text-white"
                }`}
              >
                <span
                  className={`w-4 h-4 rounded-full text-[10px] flex items-center justify-center font-bold ${
                    active ? "bg-black text-white" : "bg-neutral-800 text-neutral-400"
                  }`}
                >
                  {s.step}
                </span>
                {s.icon}
                <span>{s.label}</span>
                {s.badge && (
                  <span
                    className={`text-[10px] px-1.5 py-0.5 rounded ${
                      active ? "bg-black/10 text-black" : "bg-neutral-800 text-neutral-400"
                    }`}
                  >
                    {s.badge}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {stage === "idea" && notebook.status === "COMPLETED" && (
          <button
            type="button"
            onClick={() => setStage("findings")}
            className="text-xs font-semibold text-emerald-400 hover:text-emerald-300 px-3 py-1.5 cursor-pointer"
          >
            View Findings &rarr;
          </button>
        )}
      </div>

      {stage === "idea" && (
        <div className="space-y-5">
          <IdeaSpecEditor
            key={`${notebook.id}-${notebook.idea_spec.problem}-${notebook.idea_spec.method}-${notebook.idea_spec.data}-${notebook.idea_spec.domain}`}
            title={notebook.title}
            spec={notebook.idea_spec}
            status={notebook.status}
            readOnly={isDemo}
            onSave={onSaveSpec}
            onValidate={handleValidateClick}
          />

          <LivePipelineTracker
            status={notebook.status}
            events={notebook.events}
            sourceHealth={notebook.source_health}
          />

          <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-2">
            <div className="flex items-center gap-2 text-xs font-semibold text-white">
              <FileText className="w-3.5 h-3.5 text-neutral-400" />
              Original Raw Idea Submission
            </div>
            <p className="text-xs text-neutral-400 leading-relaxed">{notebook.raw_idea}</p>
          </div>
        </div>
      )}

      {stage === "findings" && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-3.5">
              <p className="text-[11px] text-neutral-500 uppercase">Closest Works</p>
              <p className="text-xl font-bold text-white mt-0.5">{notebook.closest_works.length}</p>
            </div>
            <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-3.5">
              <p className="text-[11px] text-neutral-500 uppercase">Research Gaps</p>
              <p className="text-xl font-bold text-amber-300 mt-0.5">{notebook.gaps.length}</p>
            </div>
            <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-3.5">
              <p className="text-[11px] text-neutral-500 uppercase">Refined Topics</p>
              <p className="text-xl font-bold text-emerald-400 mt-0.5">{notebook.refined_topics.length}</p>
            </div>
            <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-3.5">
              <p className="text-[11px] text-neutral-500 uppercase">Indexed PDFs</p>
              <p className="text-xl font-bold text-sky-400 mt-0.5">{notebook.pdfs.length}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-800 pb-3">
            <div className="flex flex-wrap gap-2">
              {findingsTabs.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => handleSelectFindingsTab(t.id)}
                  className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium border cursor-pointer ${
                    findingsTab === t.id
                      ? "bg-white text-black border-white"
                      : "bg-neutral-950 text-neutral-300 border-neutral-800 hover:border-neutral-600"
                  }`}
                >
                  {t.icon}
                  {t.label}
                </button>
              ))}
            </div>
            <div className="flex items-center gap-2">
              {(findingsTab === "graph" || findingsTab === "timeline" || findingsTab === "matrix") &&
                !isDemo && (
                  <button
                    type="button"
                    disabled={loadingDiscovery}
                    onClick={() => void loadDiscovery(true)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-800 bg-neutral-950 px-3 py-1.5 text-xs text-neutral-300 hover:border-neutral-600 cursor-pointer"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${loadingDiscovery ? "animate-spin" : ""}`} />
                    Refresh
                  </button>
                )}
              <button
                type="button"
                onClick={() => setStage("chat")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-700 bg-neutral-900 px-3 py-1.5 text-xs font-semibold text-white hover:border-neutral-500 cursor-pointer"
              >
                <MessageSquare className="w-3.5 h-3.5 text-emerald-400" />
                Ask Questions in Cited Chat &rarr;
              </button>
            </div>
          </div>

          {findingsTab === "overview" && (
            <GapsAndTopicsPanel
              noCloseMatch={notebook.no_close_match}
              reportSummary={notebook.report_summary}
              gaps={notebook.gaps}
              topics={notebook.refined_topics}
              works={notebook.closest_works}
            />
          )}
          {findingsTab === "works" && <ClosestWorksTable works={notebook.closest_works} />}
          {findingsTab === "map" && <SimilarityMap data={notebook.similarity_map} />}
          {(findingsTab === "graph" || findingsTab === "timeline" || findingsTab === "matrix") && (
            <>
              {loadingDiscovery && !discovery ? (
                <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-6 text-xs text-neutral-400">
                  Building citation network, knowledge graph, reliability scores &amp; matrix...
                </div>
              ) : discovery ? (
                <>
                  {findingsTab === "graph" && <KnowledgeGraphPanel data={discovery} />}
                  {findingsTab === "timeline" && <TimelineAndReliabilityPanel data={discovery} />}
                  {findingsTab === "matrix" && (
                    <ComparisonMatrixPanel rows={discovery.comparison_matrix} />
                  )}
                </>
              ) : (
                <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-6 text-xs text-neutral-400">
                  Click Refresh to build discovery analytics for this notebook.
                </div>
              )}
            </>
          )}
          {findingsTab === "methodology" && (
            <>
              {loadingMethodology && !methodology ? (
                <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-6 text-xs text-neutral-400">
                  Evaluating gap scores, novelty overlap, methodology rules &amp; reproducibility...
                </div>
              ) : methodology ? (
                <MethodologyAndNoveltyPanel data={methodology} />
              ) : (
                <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-6 text-xs text-neutral-400">
                  Unable to load methodology analysis.
                </div>
              )}
            </>
          )}
        </div>
      )}

      {stage === "chat" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <div className="lg:col-span-4 space-y-4">
            <PdfSourcesPanel
              notebookId={notebook.id}
              pdfs={notebook.pdfs}
              readOnly={isDemo}
              onChange={onRefresh}
            />
            <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-2">
              <p className="text-xs font-semibold text-white">Grounded RAG Context</p>
              <p className="text-xs text-neutral-400 leading-relaxed">
                Chat answers retrieve passages from your selected PDFs and the{" "}
                <span className="text-white font-medium">{notebook.closest_works.length}</span>{" "}
                validated scholarly works in this notebook, with inline verbatim citations.
              </p>
            </div>
          </div>

          <div className="lg:col-span-8">
            <NotebookChat
              notebookId={notebook.id}
              initialMessages={notebook.chat_messages}
              isDemo={isDemo}
            />
          </div>
        </div>
      )}

      {stage === "studio" && !isDemo && <ResearchStudioPanel notebookId={notebook.id} />}
    </div>
  );
}
