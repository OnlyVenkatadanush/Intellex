"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  FlaskConical,
  Home,
  Layers,
  LogOut,
  Menu,
  MessageSquare,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  PenTool,
  Plus,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import type { NotebookSummary } from "@/types/notebook";

interface Props {
  notebooks: NotebookSummary[];
  activeNotebookId?: string;
  activeNotebookTitle?: string;
  userEmail?: string;
  onDelete?: (id: string) => void;
  onLogout?: () => void;
  children: React.ReactNode;
}

export default function AppShell({
  notebooks,
  activeNotebookId,
  activeNotebookTitle,
  userEmail,
  onDelete,
  onLogout,
  children,
}: Props) {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const notebookNav = activeNotebookId
    ? [
        { href: `/notebooks/${activeNotebookId}`, label: "Idea & Validation", icon: Layers },
        { href: `/notebooks/${activeNotebookId}/literature`, label: "Literature & Matrix", icon: BookOpen },
        { href: `/notebooks/${activeNotebookId}/graph`, label: "Knowledge Graph & Map", icon: Network },
        { href: `/notebooks/${activeNotebookId}/methodology`, label: "Gaps & Methodology", icon: FlaskConical },
        { href: `/notebooks/${activeNotebookId}/chat`, label: "Cited PDF Chat", icon: MessageSquare },
        { href: `/notebooks/${activeNotebookId}/studio`, label: "Writing & Synthesis", icon: PenTool },
      ]
    : [];

  const sidebarContent = (
    <div className="flex flex-col justify-between h-full w-full min-w-0 overflow-hidden p-3 gap-4">
      <div className="space-y-4 min-w-0 w-full">
        <div className="flex items-center justify-between px-1">
          <Link href="/" className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-lg bg-white text-black font-extrabold flex items-center justify-center text-sm shrink-0">
              IX
            </div>
            {!collapsed && <span className="font-bold text-white tracking-tight truncate">Intellex</span>}
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((v) => !v)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="hidden md:inline-flex p-1.5 rounded-lg text-neutral-400 hover:text-white hover:bg-neutral-900 cursor-pointer"
          >
            {collapsed ? <PanelLeftOpen className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
          </button>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
            className="md:hidden p-1.5 rounded-lg text-neutral-400 hover:text-white"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="space-y-1.5">
          <Link
            href="/workspace"
            onClick={() => setMobileOpen(false)}
            className={`flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-semibold transition-colors ${
              pathname === "/workspace"
                ? "bg-white text-black"
                : "bg-neutral-900 text-white hover:bg-neutral-800"
            }`}
          >
            <Plus className="w-4 h-4 shrink-0" />
            {!collapsed && <span>New Research</span>}
          </Link>
          <Link
            href="/"
            onClick={() => setMobileOpen(false)}
            className="flex items-center gap-2.5 px-3 py-1.5 rounded-xl text-xs text-neutral-400 hover:text-white hover:bg-neutral-900 transition-colors"
          >
            <Home className="w-3.5 h-3.5 shrink-0" />
            {!collapsed && <span>Home Overview</span>}
          </Link>
          <Link
            href="/demo"
            onClick={() => setMobileOpen(false)}
            className="flex items-center gap-2.5 px-3 py-1.5 rounded-xl text-xs text-emerald-400 hover:bg-emerald-500/10 transition-colors"
          >
            <Sparkles className="w-3.5 h-3.5 shrink-0" />
            {!collapsed && <span>Live Demo</span>}
          </Link>
        </div>

        {notebookNav.length > 0 && (
          <div className="space-y-1 pt-2 border-t border-neutral-900 min-w-0">
            {!collapsed && (
              <p className="px-2 pb-1 text-[10px] uppercase tracking-wider text-neutral-500 font-semibold truncate block">
                {activeNotebookTitle || "Active Notebook"}
              </p>
            )}
            {notebookNav.map((item) => {
              const Icon = item.icon;
              const isActive = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  title={collapsed ? item.label : undefined}
                  className={`flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium transition-colors min-w-0 ${
                    isActive
                      ? "bg-white text-black font-semibold"
                      : "text-neutral-300 hover:text-white hover:bg-neutral-900"
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </Link>
              );
            })}
          </div>
        )}

        {!collapsed && (
          <div className="space-y-1 pt-2 border-t border-neutral-900 max-h-[34vh] overflow-y-auto pr-1">
            <p className="px-2 pb-1 text-[10px] uppercase tracking-wider text-neutral-500 font-semibold">
              Recent Notebooks ({notebooks.length})
            </p>
            {notebooks.map((nb) => {
              const active = nb.id === activeNotebookId;
              return (
                <div
                  key={nb.id}
                  className={`group flex items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-xs transition-colors ${
                    active ? "bg-neutral-900 text-white" : "text-neutral-400 hover:bg-neutral-900 hover:text-white"
                  }`}
                >
                  <Link
                    href={`/notebooks/${nb.id}`}
                    onClick={() => setMobileOpen(false)}
                    className="truncate flex-1"
                  >
                    {nb.title}
                  </Link>
                  {onDelete && (
                    <button
                      type="button"
                      onClick={() => onDelete(nb.id)}
                      aria-label={`Delete ${nb.title}`}
                      className="opacity-0 group-hover:opacity-100 text-neutral-500 hover:text-red-400 cursor-pointer"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {userEmail && onLogout && (
        <div className="pt-3 border-t border-neutral-900 flex items-center justify-between gap-2 px-1">
          {!collapsed && <span className="text-xs text-neutral-400 truncate">{userEmail}</span>}
          <button
            type="button"
            onClick={onLogout}
            aria-label="Sign out"
            title="Sign out"
            className="p-1.5 rounded-lg text-neutral-400 hover:text-white hover:bg-neutral-900 cursor-pointer shrink-0"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  );

  return (
    <div className="min-h-screen bg-black text-white flex flex-col md:flex-row">
      <div className="md:hidden sticky top-0 z-30 flex items-center justify-between px-4 h-14 border-b border-neutral-900 bg-neutral-950/95 backdrop-blur">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation"
            className="p-1.5 rounded-lg text-neutral-300 hover:text-white hover:bg-neutral-900"
          >
            <Menu className="w-5 h-5" />
          </button>
          <span className="font-bold text-sm tracking-tight">Intellex</span>
        </div>
        <Link href="/workspace" className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-white text-black">
          + New
        </Link>
      </div>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden flex">
          <div className="w-72 bg-neutral-950 border-r border-neutral-800 h-full">{sidebarContent}</div>
          <div className="flex-1 bg-black/70" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      <aside
        className={`hidden md:flex shrink-0 border-r border-neutral-900 bg-neutral-950 sticky top-0 h-screen overflow-hidden transition-all ${
          collapsed ? "w-16" : "w-64"
        }`}
      >
        {sidebarContent}
      </aside>

      <main className="flex-1 min-w-0 flex flex-col">{children}</main>
    </div>
  );
}
