"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import NotebookSidebar from "@/components/notebooks/NotebookSidebar";
import NotebookWorkspace, { type WorkspaceStage } from "@/components/notebooks/NotebookWorkspace";
import { apiFetch, streamSSE } from "@/lib/api";
import type { ExecutionEvent, IdeaSpec, NotebookDetail, NotebookSummary } from "@/types/notebook";

interface UserProfile {
  id: string;
  email: string;
  role: string;
}

export default function NotebookPage() {
  const params = useParams<{ id: string }>();
  const notebookId = params.id;
  const router = useRouter();

  const [user, setUser] = useState<UserProfile | null>(null);
  const [notebooks, setNotebooks] = useState<NotebookSummary[]>([]);
  const [notebook, setNotebook] = useState<NotebookDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [initialStage] = useState<WorkspaceStage | undefined>(() => {
    if (typeof window === "undefined") return undefined;
    const view = new URLSearchParams(window.location.search).get("view");
    return view === "idea" || view === "findings" || view === "chat" || view === "studio" ? view : undefined;
  });
  const streamAbortRef = useRef<AbortController | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [me, list, detail] = await Promise.all([
        apiFetch<UserProfile>("/api/auth/me"),
        apiFetch<NotebookSummary[]>("/api/notebooks?limit=50"),
        apiFetch<NotebookDetail>(`/api/notebooks/${notebookId}`),
      ]);
      setUser(me);
      setNotebooks(list);
      setNotebook(detail);
    } catch (err) {
      const status = (err as Error & { status?: number }).status;
      if (status === 401) router.push("/login");
      else if (status === 404) router.push("/workspace");
    } finally {
      setLoading(false);
    }
  }, [notebookId, router]);

  const attachStream = useCallback(() => {
    if (streamAbortRef.current) return;
    const controller = new AbortController();
    streamAbortRef.current = controller;

    void streamSSE(
      `/api/notebooks/${notebookId}/stream`,
      { method: "GET" },
      (_name, payload) => {
        if (!payload || typeof payload !== "object") return;
        const ev = payload as ExecutionEvent;
        setNotebook((prev) => {
          if (!prev) return prev;
          const isDup = prev.events.some(
            (e) => e.stage === ev.stage && e.status === ev.status && e.message === ev.message
          );
          return {
            ...prev,
            status: ev.stage || prev.status,
            events: isDup ? prev.events : [...prev.events, ev],
          };
        });
        if (ev.stage === "COMPLETED" || ev.stage === "FAILED") {
          streamAbortRef.current = null;
          void loadAll();
        }
      },
      controller.signal
    )
      .catch(() => {})
      .finally(() => {
        if (streamAbortRef.current === controller) {
          streamAbortRef.current = null;
        }
      });
  }, [notebookId, loadAll]);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiFetch<UserProfile>("/api/auth/me"),
      apiFetch<NotebookSummary[]>("/api/notebooks?limit=50"),
      apiFetch<NotebookDetail>(`/api/notebooks/${notebookId}`),
    ])
      .then(([me, list, detail]) => {
        if (!active) return;
        setUser(me);
        setNotebooks(list);
        setNotebook(detail);
      })
      .catch((err) => {
        if (!active) return;
        const status = (err as Error & { status?: number }).status;
        if (status === 401) router.push("/login");
        else if (status === 404) router.push("/workspace");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
      streamAbortRef.current?.abort();
      streamAbortRef.current = null;
    };
  }, [notebookId, router]);

  const notebookStatus = notebook?.status;
  const isValidationActive = Boolean(
    notebookStatus && !["DRAFT", "READY", "COMPLETED", "FAILED"].includes(notebookStatus)
  );
  useEffect(() => {
    if (!isValidationActive) return;
    attachStream();
    return () => {
      streamAbortRef.current?.abort();
      streamAbortRef.current = null;
    };
  }, [isValidationActive, attachStream]);

  const handleSaveSpec = async (updated: { title: string } & IdeaSpec) => {
    const res = await apiFetch<NotebookDetail>(`/api/notebooks/${notebookId}/idea`, {
      method: "PATCH",
      body: JSON.stringify(updated),
    });
    setNotebook(res);
  };

  const handleValidate = async () => {
    streamAbortRef.current?.abort();
    streamAbortRef.current = null;
    await apiFetch(`/api/notebooks/${notebookId}/validate`, { method: "POST" });
    setNotebook((prev) => (prev ? { ...prev, status: "QUEUED", events: [] } : prev));
  };

  const handleDelete = async (id: string) => {
    await apiFetch(`/api/notebooks/${id}`, { method: "DELETE" });
    if (id === notebookId) router.push("/workspace");
    else setNotebooks((prev) => prev.filter((n) => n.id !== id));
  };

  const handleLogout = async () => {
    await apiFetch("/api/auth/logout", { method: "POST" });
    router.push("/login");
  };

  if (loading || !notebook) {
    return (
      <div className="min-h-screen bg-black text-neutral-400 flex items-center justify-center text-sm">
        Loading research notebook...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-black text-white flex flex-col md:flex-row">
      <NotebookSidebar
        notebooks={notebooks}
        activeId={notebook.id}
        userEmail={user?.email}
        onDelete={handleDelete}
        onLogout={handleLogout}
      />
      <main className="flex-1 p-5 md:p-8 overflow-y-auto space-y-4">
        <div className="flex items-center gap-2 text-xs text-neutral-400">
          <Link href="/workspace" className="hover:text-white transition-colors">
            Workspace
          </Link>
          <span>/</span>
          <span className="text-neutral-200 font-medium truncate">{notebook.title}</span>
        </div>
        <NotebookWorkspace
          key={`${notebook.id}-${initialStage ?? "auto"}`}
          notebook={notebook}
          initialStage={initialStage}
          onRefresh={loadAll}
          onSaveSpec={handleSaveSpec}
          onValidate={handleValidate}
        />
      </main>
    </div>
  );
}
