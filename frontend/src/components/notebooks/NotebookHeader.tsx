"use client";

import Link from "next/link";
import type { NotebookDetail } from "@/types/notebook";

interface Props {
  notebook: NotebookDetail;
  sectionTitle: string;
  subtitle: string;
  rightSlot?: React.ReactNode;
}

export default function NotebookHeader({ notebook, sectionTitle, subtitle, rightSlot }: Props) {
  return (
    <header className="border-b border-neutral-900 bg-neutral-950/70 px-6 py-4">
      <div className="max-w-6xl mx-auto flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1 min-w-0">
          <div className="flex items-center gap-2 text-xs text-neutral-400">
            <Link href="/workspace" className="hover:text-white transition-colors">
              Workspace
            </Link>
            <span>/</span>
            <Link href={`/notebooks/${notebook.id}`} className="hover:text-white truncate max-w-[240px]">
              {notebook.title}
            </Link>
            <span>/</span>
            <span className="text-neutral-200 font-medium">{sectionTitle}</span>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-lg md:text-xl font-bold text-white tracking-tight">{sectionTitle}</h1>
            <span
              className={`text-[10px] px-2 py-0.5 rounded-full border font-semibold ${
                notebook.status === "COMPLETED"
                  ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                  : notebook.status === "FAILED"
                    ? "bg-red-500/10 border-red-500/30 text-red-300"
                    : "bg-neutral-900 border-neutral-800 text-neutral-300"
              }`}
            >
              {notebook.status}
            </span>
          </div>
          <p className="text-xs text-neutral-400">{subtitle}</p>
        </div>
        {rightSlot && <div className="flex items-center gap-2">{rightSlot}</div>}
      </div>
    </header>
  );
}
