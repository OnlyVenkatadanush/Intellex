"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Clock,
  FileText,
  MessageSquare,
  Plus,
  Search,
  Sparkles,
} from "lucide-react";
import NotebookSidebar from "@/components/notebooks/NotebookSidebar";
import { apiFetch } from "@/lib/api";
import type { NotebookSummary } from "@/types/notebook";

interface UserProfile {
  id: string;
  email: string;
  role: string;
}

const PRESET_IDEAS = [
  {
    title: "Cross-Encoder Reranking & Claim Verification for Scientific RAG",
    raw_idea:
      "We propose a two-stage retrieval-augmented generation pipeline for scientific literature review combining dense bi-encoder retrieval (BGE-small) with a lightweight cross-encoder reranker (MS-MARCO MiniLM) and an entailment verification step over PubMed Central and arXiv full-text papers.",
  },
  {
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
        !q ||
        nb.title.toLowerCase().includes(q) ||
        nb.raw_idea.toLowerCase().includes(q);
      return matchesStatus && matchesQuery;
    });
  }, [notebooks, searchQuery, statusFilter]);

  const completedCount = useMemo(
    () => notebooks.filter((n) => n.status === "COMPLETED").length,
    [notebooks]
  );

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!rawIdea.trim()) return;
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
    <div className="min-h-screen bg-black text-white flex flex-col md:flex-row">
      <NotebookSidebar
        notebooks={notebooks}
        userEmail={user?.email}
        onDelete={handleDelete}
        onLogout={handleLogout}
      />

      <main className="flex-1 p-6 md:p-10 max-w-5xl space-y-8">
        <header className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <h1 className="text-2xl font-bold tracking-tight">Research Workspace</h1>
            <p className="text-xs md:text-sm text-neutral-400">
              Create a notebook to extract Problem, Method, Data &amp; Domain, validate across 6 sources, and chat with PDFs.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link
              href="/"
              className="rounded-lg border border-neutral-800 px-3 py-2 text-xs text-neutral-300 hover:border-neutral-600"
            >
              Overview
            </Link>
            <Link
              href="/demo"
              className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3.5 py-2 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/20"
            >
              <Sparkles className="w-3.5 h-3.5" />
              Live Demo
            </Link>
          </div>
        </header>

        <section className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 flex items-center justify-between">
            <div>
              <p className="text-[11px] uppercase tracking-wider text-neutral-500">Notebooks</p>
              <p className="text-2xl font-bold text-white mt-0.5">{notebooks.length}</p>
            </div>
            <BookOpen className="w-5 h-5 text-neutral-500" />
          </div>
          <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 flex items-center justify-between">
            <div>
              <p className="text-[11px] uppercase tracking-wider text-neutral-500">Validated</p>
              <p className="text-2xl font-bold text-emerald-400 mt-0.5">{completedCount}</p>
            </div>
            <CheckCircle2 className="w-5 h-5 text-emerald-500/60" />
          </div>
          <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 flex items-center justify-between">
            <div>
              <p className="text-[11px] uppercase tracking-wider text-neutral-500">Draft / Running</p>
              <p className="text-2xl font-bold text-amber-300 mt-0.5">
                {notebooks.length - completedCount}
              </p>
            </div>
            <Clock className="w-5 h-5 text-amber-400/60" />
          </div>
        </section>

        {error && (
          <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-xs text-red-300">
            {error}
          </div>
        )}

        <form onSubmit={handleCreate} className="rounded-2xl border border-neutral-800 bg-neutral-950 p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Plus className="w-4 h-4 text-emerald-400" />
              New Research Idea Notebook
            </h2>
            <div className="flex flex-wrap gap-1.5">
              {PRESET_IDEAS.map((preset, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={() => {
                    setTitle(preset.title);
                    setRawIdea(preset.raw_idea);
                  }}
                  className="text-[11px] px-2.5 py-1 rounded-full border border-neutral-800 bg-neutral-900 text-neutral-300 hover:border-neutral-600 cursor-pointer"
                >
                  Use Sample #{i + 1}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-1">
            <label className="block text-xs font-semibold uppercase tracking-wider text-neutral-400">
              Optional Notebook Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Temporal GNN Sepsis Warning on MIMIC-IV"
              className="w-full rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-sm text-white focus:outline-none focus:border-white"
            />
          </div>

          <div className="space-y-1">
            <label className="block text-xs font-semibold uppercase tracking-wider text-neutral-400">
              Describe Your Paper Idea
            </label>
            <textarea
              rows={4}
              required
              minLength={10}
              value={rawIdea}
              onChange={(e) => setRawIdea(e.target.value)}
              placeholder="Describe the research problem, proposed method, dataset/evaluation plan, and target domain..."
              className="w-full rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2.5 text-sm text-white focus:outline-none focus:border-white"
            />
          </div>

          <button
            type="submit"
            disabled={creating || rawIdea.trim().length < 10}
            className="inline-flex items-center gap-2 rounded-lg bg-white text-black px-5 py-2.5 text-sm font-semibold hover:bg-neutral-200 disabled:opacity-40 cursor-pointer"
          >
            {creating ? "Extracting 4-field spec..." : "Create Research Notebook"}
            <ArrowRight className="w-4 h-4" />
          </button>
        </form>

        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-semibold text-neutral-200">
              Your Notebooks ({filteredNotebooks.length})
            </h2>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-neutral-500 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Filter notebooks..."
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
            <div className="rounded-xl border border-dashed border-neutral-800 p-8 text-center text-xs text-neutral-500">
              No matching notebooks yet. Create one above or try a sample idea.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filteredNotebooks.map((nb) => (
                <div
                  key={nb.id}
                  className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 hover:border-neutral-600 transition-colors flex flex-col justify-between gap-4"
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

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-neutral-900">
                    <div className="flex items-center gap-2">
                      <Link
                        href={`/notebooks/${nb.id}?view=findings`}
                        className="inline-flex items-center gap-1 text-[11px] text-neutral-300 hover:text-white px-2 py-1 rounded bg-neutral-900 border border-neutral-800"
                      >
                        <FileText className="w-3 h-3" />
                        Findings
                      </Link>
                      <Link
                        href={`/notebooks/${nb.id}?view=chat`}
                        className="inline-flex items-center gap-1 text-[11px] text-neutral-300 hover:text-white px-2 py-1 rounded bg-neutral-900 border border-neutral-800"
                      >
                        <MessageSquare className="w-3 h-3" />
                        Cited Chat
                      </Link>
                    </div>
                    <Link
                      href={`/notebooks/${nb.id}`}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-white hover:text-emerald-300"
                    >
                      Open
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
