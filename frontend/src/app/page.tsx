"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Compass,
  FileText,
  Layers,
  MessageSquare,
  Network,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

const SOURCES = ["arXiv", "PubMed", "Crossref", "Semantic Scholar", "OpenAlex", "Tavily Web"];

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Frame & Edit Idea",
    desc: "Decompose your paper idea into Problem, Method, Data, and Domain — and refine any field before searching.",
    icon: Layers,
  },
  {
    step: "02",
    title: "9-Node LangGraph + 2-Stage RAG",
    desc: "Parallel search across 6 scholarly indexes, Qdrant BGE embeddings, MiniLM cross-encoder reranking, and claim verification.",
    icon: Network,
  },
  {
    step: "03",
    title: "Findings, Map & Cited Chat",
    desc: "Inspect the 10 closest works with verbatim quotes, explore the similarity map, review 3 refined topics, and chat with uploaded PDFs.",
    icon: MessageSquare,
  },
];

export default function LandingPage() {
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    let active = true;
    apiFetch<{ id: string }>("/api/auth/me")
      .then(() => {
        if (active) setSignedIn(true);
      })
      .catch(() => {
        if (active) setSignedIn(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen bg-black text-white flex flex-col">
      <header className="sticky top-0 z-30 border-b border-neutral-900 bg-black/85 backdrop-blur-md">
        <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between gap-4">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-white text-black font-extrabold flex items-center justify-center text-sm">
              IX
            </div>
            <span className="font-bold tracking-tight text-white">Intellex</span>
          </Link>

          <nav className="hidden md:flex items-center gap-6 text-xs font-medium text-neutral-400">
            <a href="#workflow" className="hover:text-white transition-colors">
              How It Works
            </a>
            <a href="#capabilities" className="hover:text-white transition-colors">
              Capabilities
            </a>
            <Link href="/demo" className="hover:text-emerald-300 text-emerald-400 transition-colors">
              Live Demo
            </Link>
          </nav>

          <div className="flex items-center gap-2.5">
            <Link
              href="/demo"
              className="hidden sm:inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-1.5 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/20"
            >
              <Sparkles className="w-3.5 h-3.5" />
              Live Demo
            </Link>
            <Link
              href={signedIn ? "/workspace" : "/login"}
              className="inline-flex items-center gap-1.5 rounded-lg bg-white text-black px-3.5 py-1.5 text-xs font-semibold hover:bg-neutral-200 transition-colors"
            >
              {signedIn ? "Open Workspace" : "Sign In"}
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1">
        <section className="max-w-6xl mx-auto px-6 pt-16 pb-14 md:pt-24 md:pb-20 text-center space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-neutral-800 bg-neutral-950 px-3.5 py-1 text-xs text-neutral-300">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
            Evidence-Backed Research Idea Validator &amp; Notebooks
          </div>

          <h1 className="text-4xl md:text-6xl font-bold tracking-tight max-w-4xl mx-auto leading-[1.08]">
            Validate your research idea before you write a single page.
          </h1>

          <p className="text-sm md:text-base text-neutral-400 max-w-2xl mx-auto leading-relaxed">
            Intellex decomposes your idea into Problem, Method, Data, and Domain, searches 6 scholarly
            indexes in parallel, verifies every claim against verbatim abstract or full-text passages,
            and gives you a dedicated notebook with PDF RAG chat.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link
              href={signedIn ? "/workspace" : "/login"}
              className="inline-flex items-center gap-2 rounded-xl bg-white text-black px-6 py-3 text-sm font-semibold hover:bg-neutral-200 transition-colors"
            >
              {signedIn ? "Go to Workspace" : "Start Validating Free"}
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              href="/demo"
              className="inline-flex items-center gap-2 rounded-xl border border-neutral-700 bg-neutral-950 px-6 py-3 text-sm font-semibold text-white hover:border-neutral-500 transition-colors"
            >
              <Sparkles className="w-4 h-4 text-emerald-400" />
              Explore Live Demo (No Sign-in)
            </Link>
          </div>

          <div className="pt-6 flex flex-wrap items-center justify-center gap-2">
            {SOURCES.map((src) => (
              <span
                key={src}
                className="text-[11px] font-medium px-3 py-1 rounded-full border border-neutral-800 bg-neutral-950 text-neutral-300"
              >
                {src}
              </span>
            ))}
          </div>
        </section>

        <section id="workflow" className="max-w-6xl mx-auto px-6 py-12 border-t border-neutral-900 space-y-8">
          <div className="text-center space-y-2">
            <h2 className="text-2xl md:text-3xl font-bold tracking-tight">How Intellex Works</h2>
            <p className="text-xs md:text-sm text-neutral-400">
              A structured three-stage workflow from raw idea to cited research studio.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {WORKFLOW_STEPS.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.step}
                  className="rounded-2xl border border-neutral-800 bg-neutral-950 p-6 space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-mono text-neutral-500">STEP {item.step}</span>
                    <Icon className="w-4 h-4 text-emerald-400" />
                  </div>
                  <h3 className="text-base font-semibold text-white">{item.title}</h3>
                  <p className="text-xs text-neutral-400 leading-relaxed">{item.desc}</p>
                </div>
              );
            })}
          </div>
        </section>

        <section id="capabilities" className="max-w-6xl mx-auto px-6 py-12 border-t border-neutral-900">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-2">
              <BookOpen className="w-4 h-4 text-white" />
              <h3 className="text-sm font-semibold">10 Closest Works</h3>
              <p className="text-xs text-neutral-400 leading-relaxed">
                Side-by-side same/different comparison across Problem, Method, Data, and Domain.
              </p>
            </div>
            <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              <h3 className="text-sm font-semibold">Verbatim Verification</h3>
              <p className="text-xs text-neutral-400 leading-relaxed">
                Every claim is backed by an exact quote labelled abstract or full text — never guessed novelty.
              </p>
            </div>
            <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-2">
              <Compass className="w-4 h-4 text-amber-400" />
              <h3 className="text-sm font-semibold">Gaps &amp; 3 Refined Topics</h3>
              <p className="text-xs text-neutral-400 leading-relaxed">
                Actionable research gaps and 3 refined topic directions grounded in supporting papers.
              </p>
            </div>
            <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-2">
              <FileText className="w-4 h-4 text-sky-400" />
              <h3 className="text-sm font-semibold">PDFs &amp; Cited RAG Chat</h3>
              <p className="text-xs text-neutral-400 leading-relaxed">
                Upload your own PDFs into any notebook and ask questions with passage-level citations.
              </p>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-neutral-900 py-6 px-6 text-center text-xs text-neutral-500">
        Intellex Research Idea Validator · LangGraph + Qdrant RAG + 6 Scholarly Indexes
      </footer>
    </div>
  );
}
