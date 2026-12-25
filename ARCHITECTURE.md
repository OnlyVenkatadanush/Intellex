# Intellex Architecture (v2 -> v3 Roadmap)

## Design Principles
- **Zero-card $0 cloud deployment:** Vercel (Next.js) + Render/Fly/Railway (FastAPI) + Supabase/Neon (PostgreSQL) + Pinecone Starter (vector search, embeddings, and reranking) + Groq/Gemini/OpenRouter free-tier LLMs.
- **Zero heavy local ML runtime:** No local 3B/7B LLMs (Ollama), no GROBID Java container, and no Docling PyTorch layout models in production.
- **Evidence-first integrity:** Every generated claim, comparison cell, gap, and chat answer is traceable to exact `abstract` / `full_text` / `pdf` passages via the unified `IntegrityEngine`.

## System Diagram

```
Next.js + TypeScript (Vercel)
  ├── /                Public landing page
  ├── /workspace       Research notebooks hub
  ├── /notebooks/[id]  3-stage studio (Idea & Validation | Findings | PDFs & Cited Chat)
  └── /demo            Public read-only validated notebook
        │ REST + SSE
FastAPI (Python 3.12+)
  ├── LangGraph 9-node validation pipeline (plan -> parallel_search -> deduplicate ->
  │   chunk_and_embed -> retrieve_and_rerank -> compare -> verify_claims -> retry -> report)
  ├── IntegrityEngine (verbatim match + numeric consistency + metadata match + support score)
  ├── PDF Ingestion (pypdf + tiktoken cl100k_base, SHA-256 deduplication)
  └── Rate-limited 6-source search (OpenAlex, arXiv, PubMed, Crossref, Semantic Scholar 1 req/s, Tavily)
        │
        ├── PostgreSQL (Supabase / Neon) — users, notebooks, papers, passages,
        │   entities, claims, evidence, graph_edges, research_memories
        └── Pinecone Serverless (or Qdrant local fallback) — per-user namespace isolation
```

## Key Choices
1. **PDF Parsing (`pypdf` + `tiktoken`):** Fast, tiny memory footprint (~30 MB), and proven for RAG chat; avoids GROBID/Docling OOM issues on 512 MB free containers.
2. **Hosted Vector + Reranking (Pinecone `multilingual-e5-large` + `bge-reranker-v2-m3`) with Local Fallback:** Keeps backend RAM minimal in production while running offline/test suites with zero external keys.
3. **Semantic Scholar 1 req/s Gate:** Enforces a process-wide async lock with a `1.05s` minimum interval between requests using the `x-api-key` header.
