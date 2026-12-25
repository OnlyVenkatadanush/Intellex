"use client";

import { useState } from "react";
import { Play, Save } from "lucide-react";
import type { IdeaSpec } from "@/types/notebook";

interface Props {
  title: string;
  spec: IdeaSpec;
  status: string;
  readOnly?: boolean;
  onSave?: (updated: { title: string } & IdeaSpec) => Promise<void>;
  onValidate?: () => Promise<void>;
}

export default function IdeaSpecEditor({
  title,
  spec,
  status,
  readOnly = false,
  onSave,
  onValidate,
}: Props) {
  const [formTitle, setFormTitle] = useState(title);
  const [problem, setProblem] = useState(spec.problem);
  const [method, setMethod] = useState(spec.method);
  const [data, setData] = useState(spec.data);
  const [domain, setDomain] = useState(spec.domain);
  const [saving, setSaving] = useState(false);
  const [running, setRunning] = useState(false);

  const isBusy = ["QUEUED", "PLANNING", "SEARCHING", "DEDUPLICATING", "EMBEDDING", "RETRIEVING", "COMPARING", "VERIFYING", "RETRYING", "REPORTING"].includes(status);

  const handleSave = async () => {
    if (!onSave) return;
    setSaving(true);
    try {
      await onSave({ title: formTitle, problem, method, data, domain });
    } finally {
      setSaving(false);
    }
  };

  const handleRun = async () => {
    if (!onSave || !onValidate) return;
    setRunning(true);
    try {
      await onSave({ title: formTitle, problem, method, data, domain });
      await onValidate();
    } finally {
      setRunning(false);
    }
  };

  return (
    <section className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-white">Structured Research Idea</h2>
          <p className="text-xs text-neutral-400">
            Review or refine the extracted Problem, Method, Data, and Domain before validation.
          </p>
        </div>
        {!readOnly && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleSave}
              disabled={saving || isBusy}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-neutral-700 text-xs font-medium text-neutral-200 hover:bg-neutral-900 disabled:opacity-40 cursor-pointer"
            >
              <Save className="w-3.5 h-3.5" />
              {saving ? "Saving..." : "Save Edits"}
            </button>
            <button
              type="button"
              onClick={handleRun}
              disabled={running || isBusy}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-white text-black text-xs font-semibold hover:bg-neutral-200 disabled:opacity-40 cursor-pointer"
            >
              <Play className="w-3.5 h-3.5" />
              {isBusy || running ? "Validating..." : "Validate Idea"}
            </button>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div className="md:col-span-2">
          <label className="block text-[11px] uppercase tracking-wider text-neutral-400 mb-1">
            Notebook Title
          </label>
          <input
            type="text"
            value={formTitle}
            disabled={readOnly}
            onChange={(e) => setFormTitle(e.target.value)}
            className="w-full rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-sm text-white focus:outline-none focus:border-white disabled:opacity-70"
          />
        </div>
        <div>
          <label className="block text-[11px] uppercase tracking-wider text-neutral-400 mb-1">
            Problem
          </label>
          <textarea
            rows={2}
            value={problem}
            disabled={readOnly}
            onChange={(e) => setProblem(e.target.value)}
            className="w-full rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-xs text-neutral-100 focus:outline-none focus:border-white disabled:opacity-70"
          />
        </div>
        <div>
          <label className="block text-[11px] uppercase tracking-wider text-neutral-400 mb-1">
            Method
          </label>
          <textarea
            rows={2}
            value={method}
            disabled={readOnly}
            onChange={(e) => setMethod(e.target.value)}
            className="w-full rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-xs text-neutral-100 focus:outline-none focus:border-white disabled:opacity-70"
          />
        </div>
        <div>
          <label className="block text-[11px] uppercase tracking-wider text-neutral-400 mb-1">
            Data
          </label>
          <textarea
            rows={2}
            value={data}
            disabled={readOnly}
            onChange={(e) => setData(e.target.value)}
            className="w-full rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-xs text-neutral-100 focus:outline-none focus:border-white disabled:opacity-70"
          />
        </div>
        <div>
          <label className="block text-[11px] uppercase tracking-wider text-neutral-400 mb-1">
            Domain
          </label>
          <textarea
            rows={2}
            value={domain}
            disabled={readOnly}
            onChange={(e) => setDomain(e.target.value)}
            className="w-full rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-xs text-neutral-100 focus:outline-none focus:border-white disabled:opacity-70"
          />
        </div>
      </div>
    </section>
  );
}
