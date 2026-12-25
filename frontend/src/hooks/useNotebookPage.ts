"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { apiFetch, streamSSE } from "@/lib/api";
import type { ExecutionEvent, NotebookDetail, NotebookSummary } from "@/types/notebook";

export interface UserProfile {
  id: string;
  email: string;
  role: string;
}

export function useNotebookPage() {
  const params = useParams<{ id: string }>();
  const notebookId = params.id;
  const router = useRouter();

  const [user, setUser] = useState<UserProfile | null>(null);
  const [notebooks, setNotebooks] = useState<NotebookSummary[]>([]);
  const [notebook, setNotebook] = useState<NotebookDetail | null>(null);
  const [loading, setLoading] = useState(true);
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

  const handleDelete = async (id: string) => {
    await apiFetch(`/api/notebooks/${id}`, { method: "DELETE" });
    if (id === notebookId) router.push("/workspace");
    else setNotebooks((prev) => prev.filter((n) => n.id !== id));
  };

  const handleLogout = async () => {
    await apiFetch("/api/auth/logout", { method: "POST" });
    router.push("/login");
  };

  return {
    notebookId,
    user,
    notebooks,
    notebook,
    setNotebook,
    loading,
    loadAll,
    streamAbortRef,
    handleDelete,
    handleLogout,
  };
}
