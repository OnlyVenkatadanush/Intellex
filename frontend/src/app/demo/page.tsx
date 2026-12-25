"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  BookOpen,
  Compass,
  FlaskConical,
  LogIn,
  MessageSquareText,
  Network,
  PenTool,
  Sparkles,
} from "lucide-react";
import NotebookChat from "@/components/chat/NotebookChat";
import ComparisonMatrixPanel from "@/components/discovery/ComparisonMatrixPanel";
import KnowledgeGraphPanel from "@/components/discovery/KnowledgeGraphPanel";
import MethodologyAndNoveltyPanel from "@/components/discovery/MethodologyAndNoveltyPanel";
import TimelineAndReliabilityPanel from "@/components/discovery/TimelineAndReliabilityPanel";
import IdeaSpecEditor from "@/components/notebooks/IdeaSpecEditor";
import PdfSourcesPanel from "@/components/pdfs/PdfSourcesPanel";
import SimilarityMap from "@/components/similarity-map/SimilarityMap";
import ClosestWorksTable from "@/components/validator/ClosestWorksTable";
import GapsAndTopicsPanel from "@/components/validator/GapsAndTopicsPanel";
import LivePipelineTracker from "@/components/validator/LivePipelineTracker";
import { apiFetch } from "@/lib/api";
import type { DiscoveryBundle } from "@/types/discovery";
import type { NotebookDetail } from "@/types/notebook";
import type { MethodologyBundle, StudioInsights } from "@/types/studio";

type DemoSection =
  | "idea"
  | "literature"
  | "graph"
  | "methodology"
  | "chat"
  | "studio";

interface DemoStudio extends StudioInsights {
  bibtex?: string[];
}

interface DemoNotebookResponse extends NotebookDetail {
  discovery?: DiscoveryBundle;
  methodology?: MethodologyBundle;
  studio?: DemoStudio;
}

const SECTIONS: {
  id: DemoSection;
  label: string;
  subtitle: string;
  icon: typeof Compass;
}[] = [
  { id: "idea", label: "Idea & Validation", subtitle: "Structured spec & live pipeline", icon: Compass },
  { id: "literature", label: "Literature & Matrix", subtitle: "10 closest works & comparison", icon: BookOpen },
  { id: "graph", label: "Knowledge Graph & Map", subtitle: "Graph, similarity & timeline", icon: Network },
  { id: "methodology", label: "Gaps & Methodology", subtitle: "Gap scoring, novelty & critic", icon: FlaskConical },
  { id: "chat", label: "Cited PDF Chat", subtitle: "Passage-grounded Q&A", icon: MessageSquareText },
  { id: "studio", label: "Writing & Synthesis", subtitle: "Conflicts, notes & BibTeX", icon: PenTool },
];

export default function DemoPage() {
  const [notebook, setNotebook] = useState<DemoNotebookResponse | null>(null);
  const [activeSection, setActiveSection] = useState<DemoSection>("idea");
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<DemoNotebookResponse>("/api/demo")
      .then(setNotebook)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load demo"));
  }, []);

  if (error) {
    return (
      <div className="min-h-screen bg-black text-white flex items-center justify-center p-6">
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-6 max-w-md space-y-3">
          <p className="text-sm text-red-300">{error}</p>
          <Link href="/" className="text-xs text-neutral-300 underline">
            Return to Home
          </Link>
        </div>
      </div>
    );
  }

  if (!notebook) {
    return (
      <div className="min-h-screen bg-black text-neutral-400 flex items-center justify-center text-sm">
        Loading interactive live demo...
      </div>
    );
  }

  const currentMeta = SECTIONS.find((s) => s.id === activeSection) ?? SECTIONS[0];

  return (
    <div className="min-h-screen bg-black text-white flex">
      <aside className="w-64 shrink-0 bg-neutral-950 border-r border-neutral-900 flex flex-col overflow-hidden">
        <div className="px-4 py-4 border-b border-neutral-900 flex items-center justify-between gap-2">
          <Link href="/" className="flex items-center gap-2 min-w-0">
            <div className="w-7 h-7 rounded-md bg-white text-black font-bold text-xs flex items-center justify-center shrink-0">
              IX
            </div>
            <span className="font-semibold text-sm tracking-tight truncate">Intellex</span>
          </Link>
          <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 shrink-0">
            LIVE DEMO
          </span>
        </div>

        <div className="px-3 py-3 border-b border-neutral-900 space-y-1.5">
          <p className="text-[10px] uppercase tracking-wider text-neutral-500 font-semibold px-2">
            Demo Snapshot
          </p>
          <p className="text-xs font-medium text-neutral-200 px-2 line-clamp-2">
            {notebook.title}
          </p>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {SECTIONS.map((section, idx) => {
            const Icon = section.icon;
            const active = activeSection === section.id;
            return (
              <button
                key={section.id}
                type="button"
                onClick={() => setActiveSection(section.id)}
                className={`w-full text-left flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-xs transition ${
                  active
                    ? "bg-white text-black font-semibold"
                    : "text-neutral-400 hover:text-white hover:bg-neutral-900"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">
                  {idx + 1}. {section.label}
                </span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-neutral-900 space-y-2">
          <Link
            href="/login"
            className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-white text-black text-xs font-semibold px-3 py-2 hover:bg-neutral-200 transition"
          >
            <LogIn className="w-3.5 h-3.5" />
            Sign In to Create Yours
          </Link>
          <Link
            href="/"
            className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg border border-neutral-800 text-neutral-300 text-xs px-3 py-2 hover:bg-neutral-900 transition"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Back to Landing
          </Link>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="border-b border-neutral-900 bg-neutral-950/70 backdrop-blur px-6 py-4 flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0 space-y-1">
            <div className="flex items-center gap-2 text-xs text-neutral-400">
              <span>Live Demo</span>
              <span>/</span>
              <span className="text-neutral-200 truncate">{currentMeta.label}</span>
            </div>
            <div className="flex items-center gap-2.5 flex-wrap">
              <h1 className="text-lg font-semibold text-white truncate">{currentMeta.label}</h1>
              <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-300">
                {notebook.status}
              </span>
            </div>
            <p className="text-xs text-neutral-400">{currentMeta.subtitle}</p>
          </div>

          <div className="flex items-center gap-2">
            <span className="hidden sm:inline-flex items-center gap-1.5 text-xs text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 px-2.5 py-1 rounded-full">
              <Sparkles className="w-3.5 h-3.5" />
              Read-Only Snapshot + Interactive Demo Chat
            </span>
          </div>
        </header>

        <main className="flex-1 p-6 max-w-7xl w-full mx-auto space-y-6">
          {activeSection === "idea" && (
            <div className="space-y-6">
              <section className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-neutral-400">
                  Submitted Research Idea
                </p>
                <p className="text-sm text-neutral-200 leading-relaxed">{notebook.raw_idea}</p>
              </section>
              {notebook.idea_spec && (
                <IdeaSpecEditor
                  title={notebook.title}
                  spec={notebook.idea_spec}
                  status={notebook.status}
                  readOnly
                />
              )}
              <LivePipelineTracker
                status={notebook.status}
                events={notebook.events}
                sourceHealth={notebook.source_health}
              />
            </div>
          )}

          {activeSection === "literature" && (
            <div className="space-y-6">
              <ClosestWorksTable works={notebook.closest_works} />
              {notebook.discovery && (
                <ComparisonMatrixPanel rows={notebook.discovery.comparison_matrix} />
              )}
            </div>
          )}

          {activeSection === "graph" && (
            <div className="space-y-6">
              {notebook.discovery && <KnowledgeGraphPanel data={notebook.discovery} />}
              {notebook.similarity_map && <SimilarityMap data={notebook.similarity_map} />}
              {notebook.discovery && <TimelineAndReliabilityPanel data={notebook.discovery} />}
            </div>
          )}

          {activeSection === "methodology" && (
            <div className="space-y-6">
              <GapsAndTopicsPanel
                noCloseMatch={notebook.no_close_match}
                reportSummary={notebook.report_summary}
                gaps={notebook.gaps}
                topics={notebook.refined_topics}
                works={notebook.closest_works}
              />
              {notebook.methodology && (
                <MethodologyAndNoveltyPanel data={notebook.methodology} />
              )}
            </div>
          )}

          {activeSection === "chat" && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-1">
                <PdfSourcesPanel
                  notebookId={notebook.id}
                  pdfs={notebook.pdfs}
                  readOnly
                  onChange={async () => {}}
                />
              </div>
              <div className="lg:col-span-2">
                <NotebookChat
                  notebookId={notebook.id}
                  initialMessages={notebook.chat_messages}
                  isDemo
                />
              </div>
            </div>
          )}

          {activeSection === "studio" && (
            <div className="space-y-6">
              <section className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold text-white">
                    Cross-Paper Candidate Contradictions
                  </h2>
                  <Link
                    href="/login"
                    className="text-xs text-emerald-400 hover:underline"
                  >
                    Sign in to edit drafts &amp; verify claims
                  </Link>
                </div>
                {(notebook.studio?.contradictions || []).length === 0 ? (
                  <p className="text-xs text-neutral-400">No conflicting metric claims detected.</p>
                ) : (
                  <div className="space-y-3">
                    {notebook.studio?.contradictions.map((c, idx) => (
                      <div key={idx} className="rounded-lg border border-neutral-800 bg-black p-4 space-y-2">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-amber-300">{c.label}</span>
                          <span className="text-[11px] font-mono text-neutral-400">{c.metric}</span>
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                          <div className="rounded border border-neutral-800 bg-neutral-950 p-3 space-y-1">
                            <p className="font-semibold text-white">
                              {c.paper_a.title} ({c.paper_a.year})
                            </p>
                            <p className="text-neutral-300">{c.paper_a.claim}</p>
                          </div>
                          <div className="rounded border border-neutral-800 bg-neutral-950 p-3 space-y-1">
                            <p className="font-semibold text-white">
                              {c.paper_b.title} ({c.paper_b.year})
                            </p>
                            <p className="text-neutral-300">{c.paper_b.claim}</p>
                          </div>
                        </div>
                        <p className="text-[11px] text-neutral-400">
                          Possible explanation: {c.possible_reasons}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
                <h2 className="text-sm font-semibold text-white">Smart Paper Annotations</h2>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {(notebook.studio?.annotations || []).map((ann, idx) => (
                    <div key={idx} className="rounded-lg border border-neutral-800 bg-black p-4 space-y-2">
                      <p className="text-xs font-semibold text-white">{ann.source_title}</p>
                      <div className="space-y-1.5">
                        {ann.items.map((item, iIdx) => (
                          <p key={iIdx} className="text-xs text-neutral-300">
                            <span className="text-emerald-400 font-medium">[{item.category}]</span>{" "}
                            {item.text}
                          </p>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </section>

              <section className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
                <h2 className="text-sm font-semibold text-white">Verified BibTeX Citations</h2>
                <pre className="rounded-lg border border-neutral-800 bg-black p-4 text-[11px] text-neutral-300 overflow-x-auto leading-relaxed">
                  {(notebook.studio?.bibtex || []).join("\n\n")}
                </pre>
              </section>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
