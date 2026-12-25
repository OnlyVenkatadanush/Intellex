"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Sparkles } from "lucide-react";
import NotebookSidebar from "@/components/notebooks/NotebookSidebar";
import { apiFetch } from "@/lib/api";
import type { NotebookSummary } from "@/types/notebook";

interface UserProfile {
  id: string;
  email: string;
  role: string;
}

export default function DashboardPage() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [notebooks, setNotebooks] = useState<NotebookSummary[]>([]);
  const [rawIdea, setRawIdea] = useState("");
  const [title, setTitle] = useState("");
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
        Loading workspace...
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

      <main className="flex-1 p-6 md:p-10 max-w-4xl space-y-8">
        <header className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <h1 className="text-2xl font-bold tracking-tight">Research Idea Validator</h1>
            <p className="text-sm text-neutral-400">
              Extract Problem, Method, Data &amp; Domain, search 6 scholarly indexes, inspect verbatim passages, and chat with PDFs.
            </p>
          </div>
          <Link
            href="/demo"
            className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3.5 py-2 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/20"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Open Live Demo
          </Link>
        </header>

        {error && (
          <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-xs text-red-300">
            {error}
          </div>
        )}

        <form onSubmit={handleCreate} className="rounded-2xl border border-neutral-800 bg-neutral-950 p-6 space-y-4">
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
              rows={5}
              required
              minLength={10}
              value={rawIdea}
              onChange={(e) => setRawIdea(e.target.value)}
              placeholder="Describe the research problem you want to solve, proposed method, dataset/evaluation plan, and target domain..."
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

        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-neutral-300">Recent Notebooks</h2>
          {notebooks.length === 0 ? (
            <p className="text-xs text-neutral-500">
              Your created research notebooks will appear here.
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {notebooks.map((nb) => (
                <Link
                  key={nb.id}
                  href={`/notebooks/${nb.id}`}
                  className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 hover:border-neutral-600 transition-colors space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-white truncate">{nb.title}</h3>
                    <span className="text-[10px] px-2 py-0.5 rounded bg-neutral-900 border border-neutral-800 text-neutral-300">
                      {nb.status}
                    </span>
                  </div>
                  <p className="text-xs text-neutral-400 line-clamp-2">{nb.raw_idea}</p>
                </Link>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
