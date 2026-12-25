"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  BookOpen,
  FlaskConical,
  MessageSquare,
  Network,
  PenTool,
  Search,
  Sparkles,
} from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import type { NotebookSummary } from "@/types/notebook";

interface UserProfile {
  id: string;
  email: string;
  role: string;
}

const PRESET_IDEAS = [
  {
    label: "Scientific RAG Reranking",
    title: "Cross-Encoder Reranking & Claim Verification for Scientific RAG",
    raw_idea:
      "We propose a two-stage retrieval-augmented generation pipeline for scientific literature review combining dense bi-encoder retrieval with a lightweight cross-encoder reranker and an entailment verification step over PubMed Central and arXiv full-text papers.",
  },
  {
    label: "Temporal GNN Sepsis",
    title: "Temporal Graph Neural Networks for Early Sepsis Prediction on MIMIC-IV",
    raw_idea:
      "Using asynchronous clinical time-series and lab measurements from MIMIC-IV, we model patient physiological trajectories as dynamic temporal graphs to predict sepsis onset 6 hours early while calibrating uncertainty under missing vital signs.",
  },
];

export default function WorkspacePage() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [notebooks, setNotebooks] = useState<NotebookSummary[]>([]);
  const [rawIdea, setRawIdea] = useState("");
  const [title, setTitle] = useState("");
  const [showTitleInput, setShowTitleInput] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");
  const router = useRouter();

  useEffect(() => {
    let active = true;
    Promise.all([
      apiFetch<UserProfile>("/api/auth/me"),
      apiFetch<NotebookSummary[]>("/api/notebooks?limit=50"),
    ])
      .then(([me, list]) => {
        if (!active) return;
        setUser(me);
        setNotebooks(list);
      })
      .catch((err) => {
        if (!active) return;
        const status = (err as Error & { status?: number }).status;
        if (status === 401) {
          router.push("/login");
          return;
        }
        setError(err instanceof Error ? err.message : "Failed to load workspace");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [router]);

  const filteredNotebooks = useMemo(() => {
    return notebooks.filter((nb) => {
      const matchesStatus = statusFilter === "ALL" || nb.status === statusFilter;
      const q = searchQuery.trim().toLowerCase();
      const matchesQuery =
        !q || nb.title.toLowerCase().includes(q) || nb.raw_idea.toLowerCase().includes(q);
      return matchesStatus && matchesQuery;
    });
  }, [notebooks, searchQuery, statusFilter]);

  const handleCreate = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (rawIdea.trim().length < 10 || creating) return;
    setCreating(true);
    setError("");
    try {
      const created = await apiFetch<{ id: string }>("/api/notebooks", {
        method: "POST",
        body: JSON.stringify({ raw_idea: rawIdea.trim(), title: title.trim() || undefined }),
      });
      router.push(`/notebooks/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create notebook");
      setCreating(false);
    }
  };

  const handleDelete = async (id: string) => {
    await apiFetch(`/api/notebooks/${id}`, { method: "DELETE" });
    setNotebooks((prev) => prev.filter((n) => n.id !== id));
  };

  const handleLogout = async () => {
    await apiFetch("/api/auth/logout", { method: "POST" });
    router.push("/login");
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-black text-neutral-400 flex items-center justify-center text-sm">
        Loading your research workspace...
      </div>
    );
  }

  return (
    <AppShell
      notebooks={notebooks}
      userEmail={user?.email}
      onDelete={handleDelete}
      onLogout={handleLogout}
    >
      <div className="flex-1 max-w-4xl w-full mx-auto px-5 md:px-10 py-10 space-y-10">
        <section className="space-y-5 pt-4">
          <div className="text-center space-y-2">
            <h1 className="text-2xl md:text-3xl font-bold tracking-tight">
              What research idea do you want to validate?
            </h1>
            <p className="text-xs md:text-sm text-neutral-400">
              Enter your paper idea below — Intellex extracts Problem, Method, Data &amp; Domain and builds a full research notebook.
            </p>
          </div>

          {error && (
            <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-xs text-red-300">
              {error}
            </div>
          )}

          <form
            onSubmit={handleCreate}
            className="rounded-2xl border border-neutral-800 bg-neutral-950 p-4 space-y-3 focus-within:border-neutral-600 transition-colors"
          >
            {showTitleInput && (
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Optional notebook title..."
                className="w-full rounded-xl bg-black border border-neutral-800 px-3.5 py-2 text-xs text-white focus:outline-none focus:border-neutral-600"
              />
            )}

            <textarea
              rows={4}
              required
              minLength={10}
              value={rawIdea}
              onChange={(e) => setRawIdea(e.target.value)}
              onKeyDown={(e) => {
                if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
                  e.preventDefault();
                  void handleCreate();
                }
              }}
              placeholder="Describe your research problem, proposed method, dataset/evaluation plan, and target domain..."
              className="w-full bg-transparent text-sm text-white placeholder-neutral-500 focus:outline-none resize-none"
            />

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-neutral-900">
              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setShowTitleInput((v) => !v)}
                  className="text-[11px] px-2.5 py-1 rounded-lg border border-neutral-800 text-neutral-400 hover:text-white cursor-pointer"
                >
                  {showTitleInput ? "Hide Title" : "+ Custom Title"}
                </button>
                {PRESET_IDEAS.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() => {
                      setTitle(preset.title);
                      setRawIdea(preset.raw_idea);
                      setShowTitleInput(true);
                    }}
                    className="inline-flex items-center gap-1 text-[11px] px-2.5 py-1 rounded-lg border border-neutral-800 bg-neutral-900 text-neutral-300 hover:border-neutral-600 cursor-pointer"
                  >
                    <Sparkles className="w-3 h-3 text-emerald-400" />
                    {preset.label}
                  </button>
                ))}
              </div>

              <button
                type="submit"
                disabled={creating || rawIdea.trim().length < 10}
                className="inline-flex items-center gap-2 rounded-xl bg-white text-black px-4 py-2 text-xs font-semibold hover:bg-neutral-200 disabled:opacity-40 cursor-pointer"
              >
                {creating ? "Creating Notebook..." : "Create & Extract Spec"}
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </form>
        </section>

        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-semibold text-neutral-200">
              Your Research Notebooks ({filteredNotebooks.length})
            </h2>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-neutral-500 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search notebooks..."
                  className="rounded-lg bg-neutral-950 border border-neutral-800 pl-8 pr-3 py-1.5 text-xs text-white focus:outline-none focus:border-neutral-600"
                />
              </div>
              {(["ALL", "COMPLETED", "DRAFT"] as const).map((st) => (
                <button
                  key={st}
                  type="button"
                  onClick={() => setStatusFilter(st)}
                  className={`px-2.5 py-1.5 rounded-lg text-[11px] font-medium border cursor-pointer ${
                    statusFilter === st
                      ? "bg-white text-black border-white"
                      : "bg-neutral-950 text-neutral-400 border-neutral-800 hover:border-neutral-600"
                  }`}
                >
                  {st}
                </button>
              ))}
            </div>
          </div>

          {filteredNotebooks.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-neutral-800 p-8 text-center text-xs text-neutral-500">
              No matching notebooks yet. Use one of the sample ideas above or enter your own.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filteredNotebooks.map((nb) => (
                <div
                  key={nb.id}
                  className="rounded-2xl border border-neutral-800 bg-neutral-950 p-5 hover:border-neutral-600 transition-colors flex flex-col justify-between gap-4"
                >
                  <div className="space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <Link
                        href={`/notebooks/${nb.id}`}
                        className="text-sm font-semibold text-white hover:underline line-clamp-1"
                      >
                        {nb.title}
                      </Link>
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded border shrink-0 font-medium ${
                          nb.status === "COMPLETED"
                            ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                            : nb.status === "FAILED"
                              ? "bg-red-500/10 border-red-500/30 text-red-300"
                              : "bg-neutral-900 border-neutral-800 text-neutral-300"
                        }`}
                      >
                        {nb.status}
                      </span>
                    </div>
                    <p className="text-xs text-neutral-400 line-clamp-2 leading-relaxed">
                      {nb.raw_idea}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5 pt-2 border-t border-neutral-900">
                    <Link
                      href={`/notebooks/${nb.id}/literature`}
                      className="inline-flex items-center gap-1 text-[11px] text-neutral-300 hover:text-white px-2 py-1 rounded-lg bg-neutral-900 border border-neutral-800"
                    >
                      <BookOpen className="w-3 h-3" />
                      Literature
                    </Link>
                    <Link
                      href={`/notebooks/${nb.id}/graph`}
                      className="inline-flex items-center gap-1 text-[11px] text-neutral-300 hover:text-white px-2 py-1 rounded-lg bg-neutral-900 border border-neutral-800"
                    >
                      <Network className="w-3 h-3" />
                      Graph
                    </Link>
                    <Link
                      href={`/notebooks/${nb.id}/methodology`}
                      className="inline-flex items-center gap-1 text-[11px] text-neutral-300 hover:text-white px-2 py-1 rounded-lg bg-neutral-900 border border-neutral-800"
                    >
                      <FlaskConical className="w-3 h-3" />
                      Method
                    </Link>
                    <Link
                      href={`/notebooks/${nb.id}/chat`}
                      className="inline-flex items-center gap-1 text-[11px] text-neutral-300 hover:text-white px-2 py-1 rounded-lg bg-neutral-900 border border-neutral-800"
                    >
                      <MessageSquare className="w-3 h-3" />
                      Chat
                    </Link>
                    <Link
                      href={`/notebooks/${nb.id}/studio`}
                      className="inline-flex items-center gap-1 text-[11px] text-neutral-300 hover:text-white px-2 py-1 rounded-lg bg-neutral-900 border border-neutral-800"
                    >
                      <PenTool className="w-3 h-3" />
                      Studio
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
}
