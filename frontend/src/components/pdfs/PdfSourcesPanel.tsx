"use client";

import { useRef, useState } from "react";
import { FileText, Trash2, Upload } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { NotebookPdf } from "@/types/notebook";

interface Props {
  notebookId: string;
  pdfs: NotebookPdf[];
  readOnly?: boolean;
  onChange: () => Promise<void>;
}

export default function PdfSourcesPanel({ notebookId, pdfs, readOnly = false, onChange }: Props) {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);

  const handleUpload = async (file: File) => {
    setError("");
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      await apiFetch(`/api/notebooks/${notebookId}/pdfs`, {
        method: "POST",
        body: form,
      });
      await onChange();
    } catch (err) {
      setError(err instanceof Error ? err.message : "PDF upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleToggle = async (pdf: NotebookPdf) => {
    if (readOnly) return;
    await apiFetch(`/api/notebooks/${notebookId}/pdfs/${pdf.id}`, {
      method: "PATCH",
      body: JSON.stringify({ selected: !pdf.selected }),
    });
    await onChange();
  };

  const handleDelete = async (pdfId: string) => {
    if (readOnly) return;
    await apiFetch(`/api/notebooks/${notebookId}/pdfs/${pdfId}`, {
      method: "DELETE",
    });
    await onChange();
  };

  return (
    <section className="rounded-xl border border-neutral-800 bg-neutral-950 p-4 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-white">Notebook PDFs</h3>
          <p className="text-[11px] text-neutral-400">
            Selected PDFs are searched alongside matched papers in notebook chat.
          </p>
        </div>
        {!readOnly && (
          <>
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,application/pdf"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void handleUpload(file);
                e.target.value = "";
              }}
            />
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              disabled={uploading}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white text-black text-xs font-semibold hover:bg-neutral-200 disabled:opacity-50 cursor-pointer"
            >
              <Upload className="w-3.5 h-3.5" />
              {uploading ? "Indexing..." : "Upload PDF"}
            </button>
          </>
        )}
      </div>

      {error && <p className="text-xs text-red-400">{error}</p>}

      {pdfs.length === 0 ? (
        <p className="text-xs text-neutral-500">No PDFs uploaded to this notebook yet.</p>
      ) : (
        <div className="space-y-2">
          {pdfs.map((pdf) => (
            <div
              key={pdf.id}
              className="flex items-center justify-between gap-2 rounded-lg border border-neutral-800 bg-neutral-900/60 px-3 py-2"
            >
              <label className="flex items-center gap-2.5 min-w-0 flex-1 cursor-pointer">
                <input
                  type="checkbox"
                  checked={pdf.selected}
                  disabled={readOnly}
                  onChange={() => void handleToggle(pdf)}
                  className="rounded border-neutral-600 accent-white"
                />
                <FileText className="w-4 h-4 text-sky-400 shrink-0" />
                <div className="min-w-0">
                  <p className="text-xs font-medium text-white truncate">{pdf.filename}</p>
                  <p className="text-[10px] text-neutral-400">
                    {pdf.total_tokens.toLocaleString()} tokens · {pdf.chunk_count} chunks
                  </p>
                </div>
              </label>
              {!readOnly && (
                <button
                  type="button"
                  onClick={() => void handleDelete(pdf.id)}
                  title="Remove PDF"
                  className="p-1 text-neutral-500 hover:text-red-400 cursor-pointer"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
