"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Sparkles } from "lucide-react";
import NotebookWorkspace from "@/components/notebooks/NotebookWorkspace";
import { apiFetch } from "@/lib/api";
import type { NotebookDetail } from "@/types/notebook";

export default function DemoPage() {
  const [notebook, setNotebook] = useState<NotebookDetail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<NotebookDetail>("/api/demo")
      .then(setNotebook)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load demo"));
  }, []);

  return (
    <div className="min-h-screen bg-black text-white">
      <header className="border-b border-neutral-800 bg-neutral-950 px-6 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-xs text-neutral-300 hover:text-white"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Workspace
          </Link>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-300">
            <Sparkles className="w-3.5 h-3.5" />
            Live Demo — Real Validated Papers Snapshot
          </span>
        </div>
        <Link
          href="/login"
          className="rounded-lg bg-white text-black px-3.5 py-1.5 text-xs font-semibold hover:bg-neutral-200"
        >
          Sign In to Validate Your Idea
        </Link>
      </header>

      <main className="max-w-7xl mx-auto p-5 md:p-8">
        {error && (
          <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-4 text-xs text-red-300">
            {error}
          </div>
        )}
        {!notebook && !error && (
          <p className="text-sm text-neutral-400">Loading live demo notebook...</p>
        )}
        {notebook && (
          <NotebookWorkspace
            notebook={notebook}
            isDemo
            onRefresh={async () => {}}
          />
        )}
      </main>
    </div>
  );
}
