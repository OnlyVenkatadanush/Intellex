"use client";

import Link from "next/link";
import { BookOpen, LogOut, Plus, Sparkles, Trash2 } from "lucide-react";
import type { NotebookSummary } from "@/types/notebook";

interface Props {
  notebooks: NotebookSummary[];
  activeId?: string;
  userEmail?: string;
  onDelete?: (id: string) => void;
  onLogout?: () => void;
  onNewClick?: () => void;
}

export default function NotebookSidebar({
  notebooks,
  activeId,
  userEmail,
  onDelete,
  onLogout,
  onNewClick,
}: Props) {
  return (
    <aside className="w-full md:w-72 shrink-0 border-b md:border-b-0 md:border-r border-neutral-800 bg-neutral-950 flex flex-col justify-between p-4 gap-4">
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-white text-black font-extrabold flex items-center justify-center text-sm">
              IX
            </div>
            <span className="font-bold text-white tracking-tight">Intellex</span>
          </Link>
          <Link
            href="/demo"
            className="inline-flex items-center gap-1 text-xs font-medium px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/20"
          >
            <Sparkles className="w-3 h-3" />
            Live Demo
          </Link>
        </div>

        {onNewClick ? (
          <button
            type="button"
            onClick={onNewClick}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-white text-black text-sm font-semibold hover:bg-neutral-200 transition-colors cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            New Notebook
          </button>
        ) : (
          <Link
            href="/workspace"
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-white text-black text-sm font-semibold hover:bg-neutral-200 transition-colors"
          >
            <Plus className="w-4 h-4" />
            All Notebooks
          </Link>
        )}

        <div className="space-y-1.5 max-h-[55vh] overflow-y-auto pr-1">
          <p className="text-[11px] uppercase tracking-wider text-neutral-500 font-semibold px-1">
            Research Notebooks ({notebooks.length})
          </p>
          {notebooks.length === 0 ? (
            <p className="text-xs text-neutral-500 px-1 py-3">
              No notebooks yet. Enter a research idea to start.
            </p>
          ) : (
            notebooks.map((nb) => {
              const isActive = nb.id === activeId;
              return (
                <div
                  key={nb.id}
                  className={`group flex items-center justify-between gap-2 rounded-lg px-2.5 py-2 border transition-colors ${
                    isActive
                      ? "bg-neutral-900 border-white/60 text-white"
                      : "bg-neutral-950 border-neutral-900 text-neutral-300 hover:bg-neutral-900 hover:border-neutral-800"
                  }`}
                >
                  <Link href={`/notebooks/${nb.id}`} className="flex items-start gap-2 min-w-0 flex-1">
                    <BookOpen className="w-3.5 h-3.5 mt-0.5 shrink-0 text-neutral-400" />
                    <div className="min-w-0">
                      <p className="text-xs font-medium truncate">{nb.title}</p>
                      <span className="text-[10px] text-neutral-500 uppercase">{nb.status}</span>
                    </div>
                  </Link>
                  {onDelete && (
                    <button
                      type="button"
                      onClick={() => onDelete(nb.id)}
                      title="Delete notebook"
                      className="opacity-0 group-hover:opacity-100 p-1 text-neutral-500 hover:text-red-400 transition-opacity cursor-pointer"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>

      {userEmail && onLogout && (
        <div className="pt-3 border-t border-neutral-800 flex items-center justify-between gap-2">
          <span className="text-xs text-neutral-400 truncate">{userEmail}</span>
          <button
            type="button"
            onClick={onLogout}
            title="Sign out"
            className="p-1.5 rounded-md text-neutral-400 hover:text-white hover:bg-neutral-900 cursor-pointer"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      )}
    </aside>
  );
}
