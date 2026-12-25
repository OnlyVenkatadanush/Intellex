"use client";

import { useEffect, useState } from "react";
import { BookOpen, Brain, CheckCircle2, FileWarning, PenTool, Plus, Quote, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { DraftVerifyResult, MemoryItem, StudioInsights } from "@/types/studio";

export default function ResearchStudioPanel({ notebookId }: { notebookId: string }) {
  const [subTab, setSubTab] = useState<"insights" | "litrev" | "memory" | "writing">("insights");
  const [insights, setInsights] = useState<StudioInsights | null>(null);
  const [litRev, setLitRev] = useState<{ markdown: string; verified_sentences: { sentence: string; verdict: string; paper_title: string }[] } | null>(null);
  const [generatingLit, setGeneratingLit] = useState(false);

  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [memType, setMemType] = useState<MemoryItem["memory_type"]>("note");
  const [memContent, setMemContent] = useState("");

  const [citStyle, setCitStyle] = useState<"ieee" | "apa" | "mla" | "chicago" | "bibtex">("bibtex");
  const [formattedCits, setFormattedCits] = useState<{ work_id: string; title: string; formatted: string }[]>([]);
  const [draftText, setDraftText] = useState("");
  const [draftResult, setDraftResult] = useState<DraftVerifyResult | null>(null);
  const [verifyingDraft, setVerifyingDraft] = useState(false);
  const [draftError, setDraftError] = useState("");

  useEffect(() => {
    apiFetch<StudioInsights>(`/api/notebooks/${notebookId}/studio/insights`).then(setInsights).catch(() => {});
    apiFetch<{ items: MemoryItem[] }>(`/api/notebooks/${notebookId}/memory`)
      .then((res) => setMemories(res.items))
      .catch(() => {});
  }, [notebookId]);

  const handleGenerateLitRev = async () => {
    setGeneratingLit(true);
    try {
      const res = await apiFetch<{ markdown: string; verified_sentences: { sentence: string; verdict: string; paper_title: string }[] }>(
        `/api/notebooks/${notebookId}/studio/literature-review`,
        { method: "POST" }
      );
      setLitRev(res);
    } finally {
      setGeneratingLit(false);
    }
  };

  const handleAddMemory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!memContent.trim()) return;
    const created = await apiFetch<MemoryItem>(`/api/notebooks/${notebookId}/memory`, {
      method: "POST",
      body: JSON.stringify({ memory_type: memType, content: memContent.trim() }),
    });
    setMemories((prev) => [created, ...prev]);
    setMemContent("");
  };

  const handleDeleteMemory = async (id: string) => {
    await apiFetch(`/api/notebooks/${notebookId}/memory/${id}`, { method: "DELETE" });
    setMemories((prev) => prev.filter((m) => m.id !== id));
  };

  const handleFormatCitations = async (style: typeof citStyle) => {
    setCitStyle(style);
    const res = await apiFetch<{ citations: { work_id: string; title: string; formatted: string }[] }>(
      `/api/notebooks/${notebookId}/studio/format-citations`,
      { method: "POST", body: JSON.stringify({ style }) }
    );
    setFormattedCits(res.citations);
  };

  const handleVerifyDraft = async () => {
    setDraftError("");
    if (draftText.trim().length < 10) {
      setDraftError("Enter at least 10 characters to verify.");
      return;
    }
    setVerifyingDraft(true);
    try {
      const res = await apiFetch<DraftVerifyResult>(`/api/notebooks/${notebookId}/studio/verify-draft`, {
        method: "POST",
        body: JSON.stringify({ draft_text: draftText }),
      });
      setDraftResult(res);
    } catch (err) {
      setDraftError(err instanceof Error ? err.message : "Failed to verify draft.");
    } finally {
      setVerifyingDraft(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-2 border-b border-neutral-800 pb-3">
        {(
          [
            { id: "insights", label: "Conflicts & Annotations", icon: <FileWarning className="w-3.5 h-3.5" /> },
            { id: "litrev", label: "Auto Literature Review", icon: <BookOpen className="w-3.5 h-3.5" /> },
            { id: "memory", label: `Research Memory (${memories.length})`, icon: <Brain className="w-3.5 h-3.5" /> },
            { id: "writing", label: "Writing & Citations", icon: <PenTool className="w-3.5 h-3.5" /> },
          ] as const
        ).map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setSubTab(t.id)}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium border cursor-pointer ${
              subTab === t.id
                ? "bg-white text-black border-white"
                : "bg-neutral-950 text-neutral-300 border-neutral-800 hover:border-neutral-600"
            }`}
          >
            {t.icon}
            {t.label}
          </button>
        ))}
      </div>

      {subTab === "insights" && insights && (
        <div className="space-y-5">
          <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white">
              Cross-Paper Candidate Contradictions ({insights.contradictions.length})
            </h3>
            {insights.contradictions.length === 0 ? (
              <p className="text-xs text-neutral-400">No conflicting metric claims detected across retrieved works.</p>
            ) : (
              <div className="space-y-3">
                {insights.contradictions.map((c, idx) => (
                  <div key={idx} className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-3.5 text-xs space-y-2">
                    <span className="text-[10px] uppercase px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 font-semibold">
                      Candidate Conflict · {c.metric}
                    </span>
                    <p className="text-neutral-200"><strong>A ({c.paper_a.title}):</strong> {c.paper_a.claim}</p>
                    <p className="text-neutral-200"><strong>B ({c.paper_b.title}):</strong> {c.paper_b.claim}</p>
                    <p className="text-neutral-400">{c.possible_reasons}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white">Smart Paper Annotations</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {insights.annotations.map((a, idx) => (
                <div key={idx} className="rounded-lg border border-neutral-800 bg-black p-3.5 space-y-2 text-xs">
                  <p className="font-semibold text-white truncate">{a.source_title}</p>
                  {a.items.map((item, j) => (
                    <div key={j} className="text-neutral-400">
                      <span className="text-emerald-300 font-medium">[{item.category}]</span> {item.text}
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {subTab === "litrev" && (
        <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-white">Structured 6-Section Literature Review</h3>
            <button
              type="button"
              disabled={generatingLit}
              onClick={handleGenerateLitRev}
              className="rounded-lg bg-white text-black px-3.5 py-1.5 text-xs font-semibold hover:bg-neutral-200 disabled:opacity-50 cursor-pointer"
            >
              {generatingLit ? "Synthesizing..." : "Generate Cited Review"}
            </button>
          </div>
          {litRev && (
            <div className="space-y-4">
              <pre className="whitespace-pre-wrap font-sans text-xs text-neutral-200 leading-relaxed rounded-lg bg-black border border-neutral-800 p-4">
                {litRev.markdown}
              </pre>
              {litRev.verified_sentences.length > 0 && (
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-white">Integrity Engine Sentence Audit</p>
                  {litRev.verified_sentences.map((s, i) => (
                    <div key={i} className="rounded-lg border border-neutral-800 bg-black p-2.5 text-xs flex items-start justify-between gap-3">
                      <span className="text-neutral-300">{s.sentence}</span>
                      <span className="text-[10px] px-2 py-0.5 rounded bg-neutral-900 text-emerald-300 shrink-0">
                        {s.verdict}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {subTab === "memory" && (
        <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-4">
          <form onSubmit={handleAddMemory} className="flex flex-wrap gap-2">
            <select
              value={memType}
              onChange={(e) => setMemType(e.target.value as MemoryItem["memory_type"])}
              className="rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-xs text-white"
            >
              <option value="note">Note</option>
              <option value="decision">Decision</option>
              <option value="rejected_method">Rejected Method</option>
              <option value="open_question">Open Question</option>
            </select>
            <input
              type="text"
              value={memContent}
              onChange={(e) => setMemContent(e.target.value)}
              placeholder="Save a research note, decision, or open question..."
              className="flex-1 min-w-[220px] rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-xs text-white"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1 rounded-lg bg-white text-black px-3.5 py-2 text-xs font-semibold cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              Save
            </button>
          </form>

          <div className="space-y-2">
            {memories.map((m) => (
              <div key={m.id} className="rounded-lg border border-neutral-800 bg-black p-3 flex items-start justify-between gap-3 text-xs">
                <div className="space-y-1">
                  <span className="text-[10px] uppercase px-2 py-0.5 rounded bg-neutral-900 text-sky-300 font-semibold">
                    {m.memory_type}
                  </span>
                  <p className="text-neutral-200">{m.content}</p>
                </div>
                <button
                  type="button"
                  onClick={() => handleDeleteMemory(m.id)}
                  className="text-neutral-500 hover:text-red-400 cursor-pointer"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === "writing" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-white">Draft Claim &amp; Hallucination Checker</h3>
              <button
                type="button"
                disabled={verifyingDraft}
                onClick={handleVerifyDraft}
                className="rounded-lg bg-white text-black px-3 py-1.5 text-xs font-semibold disabled:opacity-50 cursor-pointer"
              >
                {verifyingDraft ? "Verifying..." : "Verify Draft"}
              </button>
            </div>
            {draftError && <p className="text-xs text-red-400">{draftError}</p>}
            <textarea
              rows={7}
              value={draftText}
              onChange={(e) => setDraftText(e.target.value)}
              placeholder="Paste a paragraph from your paper draft to verify each sentence against retrieved works..."
              className="w-full rounded-lg bg-black border border-neutral-800 p-3 text-xs text-white"
            />
            {draftResult && (
              <div className="space-y-2">
                {draftResult.quality_flags.map((q, i) => (
                  <p key={i} className="text-xs text-amber-300">{q}</p>
                ))}
                {draftResult.sentence_checks.map((s, i) => (
                  <div key={i} className="rounded-lg border border-neutral-800 bg-black p-2.5 text-xs space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-emerald-300 flex items-center gap-1">
                        <CheckCircle2 className="w-3 h-3" />
                        {s.verdict} ({s.score})
                      </span>
                      <span className="text-[10px] text-neutral-500 truncate">{s.matched_source}</span>
                    </div>
                    <p className="text-neutral-200">{s.sentence}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-white flex items-center gap-1.5">
                <Quote className="w-4 h-4 text-emerald-400" />
                Citation Formatter
              </h3>
              <div className="flex gap-1.5">
                {(["bibtex", "ieee", "apa", "mla", "chicago"] as const).map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => handleFormatCitations(st)}
                    className={`px-2 py-1 rounded text-[10px] uppercase font-semibold border cursor-pointer ${
                      citStyle === st ? "bg-white text-black border-white" : "bg-neutral-900 text-neutral-400 border-neutral-800"
                    }`}
                  >
                    {st}
                  </button>
                ))}
              </div>
            </div>
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {formattedCits.map((c) => (
                <pre key={c.work_id} className="text-[11px] font-mono text-neutral-300 bg-black border border-neutral-800 rounded-lg p-2.5 whitespace-pre-wrap">
                  {c.formatted}
                </pre>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
