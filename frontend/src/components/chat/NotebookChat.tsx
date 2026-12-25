"use client";

import { useState } from "react";
import { Send } from "lucide-react";
import { apiFetch, streamSSE } from "@/lib/api";
import CitationPopover from "@/components/chat/CitationPopover";
import ChatMarkdown from "@/components/chat/ChatMarkdown";
import type { ChatCitation, ChatMessage } from "@/types/notebook";

interface Props {
  notebookId: string;
  initialMessages: ChatMessage[];
  isDemo?: boolean;
}

export default function NotebookChat({ notebookId, initialMessages, isDemo = false }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>(initialMessages);
  const [input, setInput] = useState("");
  const [includeMatched, setIncludeMatched] = useState(true);
  const [sending, setSending] = useState(false);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = input.trim();
    if (!text || sending) return;

    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content: text,
      citations: [],
    };
    const assistantId = `assistant-${Date.now()}`;
    setMessages((prev) => [...prev, userMsg, { id: assistantId, role: "assistant", content: "", citations: [] }]);
    setInput("");
    setSending(true);

    try {
      if (isDemo) {
        const res = await apiFetch<{ answer: string; citations: ChatCitation[] }>("/api/demo/chat", {
          method: "POST",
          body: JSON.stringify({ message: text, include_matched_papers: true }),
        });
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantId ? { ...m, content: res.answer, citations: res.citations } : m))
        );
      } else {
        await streamSSE(
          `/api/notebooks/${notebookId}/chat`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: text, include_matched_papers: includeMatched }),
          },
          (eventName, data) => {
            if (eventName === "token" && typeof data === "object" && data && "text" in data) {
              const tok = String((data as { text: string }).text);
              setMessages((prev) =>
                prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + tok } : m))
              );
            } else if (eventName === "sources" && typeof data === "object" && data && "citations" in data) {
              const cits = (data as { citations: ChatCitation[] }).citations;
              setMessages((prev) =>
                prev.map((m) => (m.id === assistantId ? { ...m, citations: cits } : m))
              );
            }
          }
        );
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Chat request failed";
      setMessages((prev) =>
        prev.map((m) => (m.id === assistantId ? { ...m, content: `Error: ${msg}` } : m))
      );
    } finally {
      setSending(false);
    }
  };

  return (
    <section className="rounded-xl border border-neutral-800 bg-neutral-950 flex flex-col h-[560px]">
      <div className="px-4 py-3 border-b border-neutral-800 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-white">Cited Research Chat</h3>
          <p className="text-[11px] text-neutral-400">
            Hover or click any citation pill to inspect the exact retrieved passage.
          </p>
        </div>
        {!isDemo && (
          <label className="inline-flex items-center gap-1.5 text-xs text-neutral-300 cursor-pointer">
            <input
              type="checkbox"
              checked={includeMatched}
              onChange={(e) => setIncludeMatched(e.target.checked)}
              className="accent-white"
            />
            Include matched papers
          </label>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 ? (
          <p className="text-xs text-neutral-500">
            Ask a question about your uploaded PDFs or closest matched papers.
          </p>
        ) : (
          messages.map((msg) => (
            <div key={msg.id} className={`flex flex-col gap-1.5 ${msg.role === "user" ? "items-end" : "items-start"}`}>
              <div
                className={`max-w-[85%] rounded-xl px-3.5 py-2.5 text-xs leading-relaxed ${
                  msg.role === "user"
                    ? "bg-white text-black font-medium whitespace-pre-wrap"
                    : "bg-neutral-900 border border-neutral-800 text-neutral-100"
                }`}
              >
                {msg.role === "user" ? (
                  msg.content
                ) : msg.content ? (
                  <ChatMarkdown content={msg.content} />
                ) : sending ? (
                  "Thinking..."
                ) : (
                  ""
                )}
              </div>
              {msg.citations?.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[10px] uppercase tracking-wider text-neutral-500 font-semibold">
                    Passages
                  </span>
                  {msg.citations.map((cit, idx) => (
                    <CitationPopover key={`${msg.id}-${idx}`} citation={cit} index={idx} />
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      <form onSubmit={handleSend} className="p-3 border-t border-neutral-800 flex items-center gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about methods, datasets, or passages in this notebook..."
          className="flex-1 rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-xs text-white focus:outline-none focus:border-white"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white text-black text-xs font-semibold hover:bg-neutral-200 disabled:opacity-40 cursor-pointer"
        >
          <Send className="w-3.5 h-3.5" />
          Send
        </button>
      </form>
    </section>
  );
}
