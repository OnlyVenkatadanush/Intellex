"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  FlaskConical,
  MessageSquare,
  Network,
  PenTool,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

const SOURCES = ["arXiv", "PubMed", "Crossref", "Semantic Scholar", "OpenAlex", "Tavily Web"];

const MODULES = [
  {
    title: "Literature & Comparison Matrix",
    desc: "Compare 10–20 closest works across objectives, datasets, algorithms, metrics, and limitations with source reliability & retraction alerts.",
    icon: BookOpen,
    accent: "text-white",
  },
  {
    title: "Knowledge Graph & Evolution Map",
    desc: "Explore paper-author-method-dataset relationships, PageRank influence, 2D similarity clusters, and year-by-year method evolution.",
    icon: Network,
    accent: "text-emerald-400",
  },
  {
    title: "Gaps, Novelty & Methodology Critic",
    desc: "7-category gap evidence scoring, component novelty overlap, methodology anti-pattern checks, and OA reproducibility audits.",
    icon: FlaskConical,
    accent: "text-amber-400",
  },
  {
    title: "SciSpace-Style Cited PDF Chat",
    desc: "Upload PDFs into any notebook and ask questions in a split-pane copilot backed by Pinecone retrieval & inline [1], [2] passage popovers.",
    icon: MessageSquare,
    accent: "text-sky-400",
  },
  {
    title: "Writing & Citation Studio",
    desc: "Generate 6-section literature reviews, detect candidate conflicts, verify draft sentences, and export BibTeX, IEEE, APA, MLA, or Chicago.",
    icon: PenTool,
    accent: "text-emerald-300",
  },
  {
    title: "Zero-Hallucination Integrity Engine",
    desc: "Every claim is audited for verbatim match, numeric consistency, and metadata match — never claiming an idea is novel without evidence.",
    icon: ShieldCheck,
    accent: "text-emerald-400",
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
            <a href="#preview" className="hover:text-white transition-colors">
              Workspace Preview
            </a>
            <a href="#modules" className="hover:text-white transition-colors">
              Research Modules
            </a>
            <Link href="/demo" className="text-emerald-400 hover:text-emerald-300 transition-colors">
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
        <section className="max-w-6xl mx-auto px-6 pt-16 pb-12 md:pt-24 md:pb-16 text-center space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-neutral-800 bg-neutral-950 px-3.5 py-1 text-xs text-neutral-300">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
            Evidence-Backed Research Workspace · 6 Scholarly Indexes
          </div>

          <h1 className="text-4xl md:text-6xl font-bold tracking-tight max-w-4xl mx-auto leading-[1.06]">
            From raw paper idea to verified literature &amp; cited synthesis.
          </h1>

          <p className="text-sm md:text-base text-neutral-400 max-w-2xl mx-auto leading-relaxed">
            Built for researchers who refuse hallucinated citations. Frame your idea, compare 20 closest
            papers, explore citation graphs, audit methodology &amp; reproducibility, and chat with PDFs.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link
              href={signedIn ? "/workspace" : "/login"}
              className="inline-flex items-center gap-2 rounded-xl bg-white text-black px-6 py-3 text-sm font-semibold hover:bg-neutral-200 transition-colors"
            >
              {signedIn ? "Open Research Workspace" : "Start Free Workspace"}
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              href="/demo"
              className="inline-flex items-center gap-2 rounded-xl border border-neutral-700 bg-neutral-950 px-6 py-3 text-sm font-semibold text-white hover:border-neutral-500 transition-colors"
            >
              <Sparkles className="w-4 h-4 text-emerald-400" />
              Try Live Validated Demo
            </Link>
          </div>

          <div className="pt-5 flex flex-wrap items-center justify-center gap-2">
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

        <section id="preview" className="max-w-5xl mx-auto px-6 pb-16">
          <div className="rounded-2xl border border-neutral-800 bg-neutral-950 p-4 md:p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-neutral-900 pb-3">
              <div className="flex items-center gap-2 text-xs text-neutral-400">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-400" />
                <span>Notebook Studio · Dedicated Multi-Page Flow</span>
              </div>
              <span className="text-[11px] text-neutral-500 font-mono">
                Idea → Literature → Graph → Methodology → Cited Chat → Writing
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-12 gap-4 text-left">
              <div className="md:col-span-7 rounded-xl border border-neutral-800 bg-black p-4 space-y-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-white">Literature Matrix &amp; Integrity</span>
                  <span className="text-emerald-400 font-mono">100% Quote-Backed</span>
                </div>
                <div className="space-y-2 text-xs">
                  <div className="rounded-lg border border-neutral-900 bg-neutral-950 p-2.5 flex items-center justify-between">
                    <span className="text-neutral-200 truncate">Cross-Encoder Reranking for Scientific QA</span>
                    <span className="text-[10px] px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-300 shrink-0">
                      Method: Same
                    </span>
                  </div>
                  <div className="rounded-lg border border-neutral-900 bg-neutral-950 p-2.5 flex items-center justify-between">
                    <span className="text-neutral-200 truncate">Claim Verification with NLI Entailment</span>
                    <span className="text-[10px] px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 shrink-0">
                      Data: Different
                    </span>
                  </div>
                </div>
              </div>

              <div className="md:col-span-5 rounded-xl border border-neutral-800 bg-black p-4 space-y-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-white">Cited PDF Copilot</span>
                  <span className="text-sky-400 font-mono">Pinecone RAG</span>
                </div>
                <div className="rounded-lg border border-neutral-900 bg-neutral-950 p-2.5 text-xs text-neutral-300 space-y-1.5">
                  <p>
                    BGE-small retrieval paired with MiniLM reranking improved recall@10 by 14.2%{" "}
                    <span className="px-1.5 py-0.5 rounded bg-sky-500/10 text-sky-300 font-mono text-[10px]">
                      [1]
                    </span>
                    .
                  </p>
                  <div className="flex items-center gap-1 text-[10px] text-emerald-400">
                    <CheckCircle2 className="w-3 h-3" />
                    Verified against abstract &amp; full_text
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section id="modules" className="max-w-6xl mx-auto px-6 py-14 border-t border-neutral-900 space-y-8">
          <div className="text-center space-y-2">
            <h2 className="text-2xl md:text-3xl font-bold tracking-tight">Six Focused Research Pages</h2>
            <p className="text-xs md:text-sm text-neutral-400">
              Every capability lives on its own clean, spacious page — accessible from a persistent sidebar.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {MODULES.map((m) => {
              const Icon = m.icon;
              return (
                <div
                  key={m.title}
                  className="rounded-2xl border border-neutral-800 bg-neutral-950 p-5 space-y-2.5 hover:border-neutral-700 transition-colors"
                >
                  <Icon className={`w-5 h-5 ${m.accent}`} />
                  <h3 className="text-sm font-semibold text-white">{m.title}</h3>
                  <p className="text-xs text-neutral-400 leading-relaxed">{m.desc}</p>
                </div>
              );
            })}
          </div>
        </section>
      </main>

      <footer className="border-t border-neutral-900 py-6 px-6 text-center text-xs text-neutral-500">
        Intellex Research Workspace · LangGraph · Pinecone RAG · 6 Scholarly Indexes
      </footer>
    </div>
  );
}
