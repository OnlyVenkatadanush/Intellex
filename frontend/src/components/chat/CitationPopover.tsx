"use client";

import { useState } from "react";
import type { ChatCitation } from "@/types/notebook";

export default function CitationPopover({
  citation,
  index,
}: {
  citation: ChatCitation;
  index: number;
}) {
  const [open, setOpen] = useState(false);

  return (
    <div
      className="relative inline-block"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-neutral-900 border border-neutral-700 text-neutral-200 hover:border-white cursor-pointer"
      >
        <span>[{index + 1}]</span>
        <span className="max-w-[140px] truncate">{citation.source_title}</span>
      </button>

      {open && (
        <div className="absolute bottom-full left-0 pb-2 w-80 z-50">
          <div className="rounded-xl border border-neutral-700 bg-neutral-950 shadow-2xl overflow-hidden">
            <div className="px-3 py-2 border-b border-neutral-800 flex items-center justify-between gap-2">
              <span className="text-[11px] font-semibold text-white truncate">{citation.source_title}</span>
              <span className="text-[10px] uppercase px-1.5 py-0.5 rounded bg-neutral-800 text-sky-300 shrink-0">
                {citation.source_scope} · {Math.round(citation.score * 100)}%
              </span>
            </div>
            <div className="max-h-48 overflow-y-auto p-3 space-y-2">
              <p className="text-xs text-neutral-300 leading-relaxed whitespace-pre-wrap">{citation.text}</p>
              {citation.source_url && (
                <a
                  href={citation.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-block text-[11px] text-sky-400 underline"
                >
                  Open source ↗
                </a>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
