"use client";

import { AlertTriangle, CheckCircle2, ClipboardList, FlaskConical, ShieldAlert, Sparkles } from "lucide-react";
import type { MethodologyBundle } from "@/types/studio";

export default function MethodologyAndNoveltyPanel({ data }: { data: MethodologyBundle }) {
  const { classified_gaps, novelty_assessment, methodology_assistant } = data;

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-amber-400" />
            Gap Classification &amp; Evidence Scoring ({classified_gaps.length})
          </h3>
        </div>
        {classified_gaps.length === 0 ? (
          <p className="text-xs text-neutral-400">No gaps extracted yet. Run validation first.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {classified_gaps.map((g) => (
              <div key={g.id} className="rounded-lg border border-neutral-800 bg-black p-4 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[10px] px-2 py-0.5 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300 font-semibold">
                    {g.gap_type}
                  </span>
                  <span className="text-[10px] text-emerald-300 font-mono">
                    Confidence {g.confidence} · {g.supporting_count} support / {g.contradicting_count} contra
                  </span>
                </div>
                <p className="text-xs font-semibold text-white">{g.title}</p>
                <p className="text-xs text-neutral-400">{g.description}</p>
                {g.cited_quote && (
                  <blockquote className="text-[11px] text-neutral-300 italic border-l-2 border-neutral-700 pl-2">
                    &ldquo;{g.cited_quote}&rdquo;
                  </blockquote>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-white">Component Novelty Matrix</h3>
          <span className="text-[11px] text-neutral-400">{novelty_assessment.disclaimer}</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {novelty_assessment.components.map((c) => (
            <div key={c.component} className="rounded-lg border border-neutral-800 bg-black p-3.5 space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-white">{c.component}</span>
                <span className="text-[10px] px-2 py-0.5 rounded bg-neutral-900 border border-neutral-800 text-sky-300">
                  Overlap {Math.round(c.overlap_score * 100)}% ({c.status})
                </span>
              </div>
              <p className="text-neutral-400 line-clamp-2">{c.user_text}</p>
              <p className="text-[11px] text-neutral-500">Closest: {c.closest_paper_title}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <FlaskConical className="w-4 h-4 text-emerald-400" />
            Methodology Generator &amp; Critic
          </h3>
          <div className="text-xs space-y-2">
            <p className="text-neutral-400">
              <strong className="text-white">Baselines from literature:</strong>{" "}
              {methodology_assistant.generator.recommended_baselines.join(", ")}
            </p>
            <p className="text-neutral-400">
              <strong className="text-white">Recommended metrics:</strong>{" "}
              {methodology_assistant.generator.recommended_metrics.join(", ")}
            </p>
            <p className="text-neutral-400">
              <strong className="text-white">Validation:</strong>{" "}
              {methodology_assistant.generator.validation_setup}
            </p>
          </div>

          {methodology_assistant.critic_flags.length > 0 ? (
            <div className="space-y-2 pt-2">
              {methodology_assistant.critic_flags.map((f) => (
                <div key={f.id} className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs space-y-1">
                  <div className="flex items-center gap-1.5 font-semibold text-red-300">
                    <ShieldAlert className="w-3.5 h-3.5" />
                    {f.title} ({f.severity})
                  </div>
                  <p className="text-red-200">{f.message}</p>
                  <p className="text-emerald-300">Alternative: {f.alternative}</p>
                </div>
              ))}
            </div>
          ) : (
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-300 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4" />
              No modality or leakage anti-patterns flagged in your current 4-field spec.
            </div>
          )}
        </div>

        <div className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <ClipboardList className="w-4 h-4 text-sky-400" />
            Experiment Checklist
          </h3>
          <div className="space-y-2">
            {methodology_assistant.experiment_plan.map((item, idx) => (
              <div key={idx} className="rounded-lg border border-neutral-800 bg-black px-3 py-2 text-xs">
                <p className="font-semibold text-white">{item.experiment}</p>
                <p className="text-neutral-400">{item.purpose}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {methodology_assistant.reproducibility_audit.length > 0 && (
        <section className="rounded-xl border border-neutral-800 bg-neutral-950 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-400" />
            Reproducibility Checker (Full-Text &amp; Uploaded PDFs)
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {methodology_assistant.reproducibility_audit.map((r, idx) => (
              <div key={idx} className="rounded-lg border border-neutral-800 bg-black p-3.5 space-y-2 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-white truncate">{r.source_title}</span>
                  <span className="text-emerald-300 font-mono shrink-0">{Math.round(r.score * 100)}%</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {r.checks.map((c) => (
                    <span
                      key={c.item}
                      className={`text-[10px] px-2 py-0.5 rounded border ${
                        c.status === "found"
                          ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                          : "bg-neutral-900 border-neutral-800 text-neutral-500"
                      }`}
                    >
                      {c.item}: {c.status}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
