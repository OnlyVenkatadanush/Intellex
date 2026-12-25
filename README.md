# Intellex — Research Idea Validator & Notebooks

Intellex is a production-grade **Research Idea Validator** and **Notebook Workspace**. Researchers enter a paper idea, edit the extracted `{Problem, Method, Data, Domain}` specification, search six scholarly and web indexes in parallel, inspect the **10 closest works** marked `same` / `different` per field with verbatim passage provenance (`Abstract` vs `Full Text`), explore an interactive **Similarity Map**, review gaps and **3 refined topics**, upload PDFs, and chat with cited passages.

---

## Architecture

```mermaid
flowchart LR
    UI["Next.js 16 + TypeScript UI<br/>(Notebooks, Similarity Map, Cited Chat, /demo)"]
    API["FastAPI Gateway<br/>(HttpOnly JWT, SlowAPI, SSE Streamer)"]
    PG[("PostgreSQL 16<br/>(Alembic Migrations)")]
    RD[("Redis 7<br/>(ARQ Queue, Cache, Pub/Sub)")]
    WK["ARQ Worker<br/>(LangGraph Pipeline)"]
    QD[("Qdrant + FastEmbed<br/>(bge-small-en-v1.5 + MiniLM Reranker)")]
    SRC["6 Isolated Sources<br/>arXiv · PubMed · Crossref<br/>Semantic Scholar · OpenAlex · Web"]

    UI -->|REST + SSE| API
    API --> PG
    API --> RD
    RD --> WK
    WK --> PG
    WK --> QD
    WK --> SRC
```

### LangGraph Validation Pipeline

```text
plan -> parallel_search (6 sources, fault-isolated)
     -> deduplicate (DOI / arXiv / PMID / OpenAlex / URL / Title + OA full text)
     -> chunk_and_embed (tiktoken chunks -> FastEmbed -> Qdrant {user_id, notebook_id})
     -> retrieve_and_rerank (Qdrant dense + Xenova/ms-marco-MiniLM-L-6-v2)
     -> compare (10 closest works: same/different on Problem, Method, Data, Domain)
     -> verify_claims (deterministic verbatim substring & scope check)
     -> [if weak claims & retry_count < 2 -> retry retrieve/compare]
     -> report (Similarity Map tree + 2D coords, Gaps, 3 Refined Topics, no-novelty guard)
```

---

## Core Capabilities

- **Editable 4-Field Extraction**: Extracts `Problem`, `Method`, `Data`, and `Domain` into a draft Research Notebook so researchers can refine every field before launching validation.
- **6-Source Parallel Search & Resilience**: Queries **arXiv**, **PubMed**, **Crossref**, **Semantic Scholar**, **OpenAlex**, and **Web** (Tavily / Wikipedia + DuckDuckGo) concurrently with per-source rate limiters, circuit breakers, Redis response caching, and partial-failure isolation (a failed source never aborts a run).
- **Strict Grounding & Honest Scope**: Every comparison claim, research gap, and refined topic is verified against stored `abstract` or `full_text` passages. Weak claims trigger targeted retries (max 2). The system **never claims an idea is new**; when no close match exists, it explicitly states that no close match was found in the searched sources.
- **Research Notebooks, PDF RAG & Cited Chat**: Each notebook isolates its idea, matched papers, SHA-256 deduplicated PDFs, and streaming chat with interactive hover/click passage citations.
- **Interactive Similarity Map**: Combines a `d3-hierarchy` pan/zoom/collapse tree with a 2D PCA vector projection scatter view.
- **Public Live Demo (`/demo`)**: Instant exploration of a real pre-validated notebook snapshot without signup or API keys.

---

## External API Rate Limits & Keys

| Source | Limit / Pool | Optional Env Variable |
| :--- | :--- | :--- |
| **arXiv** | <= 1 req / 3s (`all:` AND-joined) | None |
| **PubMed E-utilities** | 3 rps (10 rps with key) + `tool` & `email` | `NCBI_API_KEY`, `POLITE_EMAIL` |
| **Crossref** | Polite Pool (`mailto`, 3–10 rps) | `POLITE_EMAIL` |
| **Semantic Scholar** | Shared pool (1 rps dedicated with key) | `SEMANTIC_SCHOLAR_API_KEY` |
| **OpenAlex** | Free API key required for search (`$1/day` free credit) | `OPENALEX_API_KEY`, `POLITE_EMAIL` |
| **Web Search** | Tavily API or Wikipedia + DuckDuckGo fallback | `TAVILY_API_KEY` |

---

## Security Controls

- **Auth & Per-User Isolation**: `bcrypt` password hashing, JWT in `HttpOnly` cookies (with Bearer support), public signup locked to `Researcher` role, and strict `user_id` ownership checks on SQL queries and Qdrant payload filters (`{user_id, notebook_id}`).
- **Rate Limiting & Input Validation**: `slowapi` backed by Redis, Pydantic v2 schemas, PDF `%PDF-` magic-byte & size checks, and SSRF validation blocking private/loopback full-text URLs.
- **Prompt Injection Defense**: External abstracts, full texts, and web snippets are sanitized and isolated inside `<untrusted_source>` delimiters; every cited quote is verified verbatim against stored source passages.

---

## Quick Start

### Docker Compose (Full Stack)

```bash
cp backend/.env.example backend/.env
docker compose up --build
```

Services: Frontend (`http://localhost:3000`), Live Demo (`http://localhost:3000/demo`), FastAPI (`http://localhost:8000/api/docs`), PostgreSQL (`5432`), Redis (`6379`), Qdrant (`6333`), and ARQ Worker.

### Local Development

```bash
# Backend
cd backend
alembic -c alembic.ini upgrade head
uvicorn backend.app.main:app --reload

# Worker (optional when Redis is running)
arq backend.app.worker.WorkerSettings

# Frontend
cd frontend
npm install && npm run dev
```

---

## Evaluation (`backend/eval/evaluate.py`)

Evaluated across 20 known ML/NLP/Vision/Bio papers described as research ideas (without title leakage) against a 38-paper real arXiv abstract corpus (`offline_corpus.json`) using `BAAI/bge-small-en-v1.5` embeddings, `Xenova/ms-marco-MiniLM-L-6-v2` cross-encoder reranking, Qdrant, and deterministic verbatim verification (`--mode corpus --limit 20`, LLM disabled to isolate retrieval & grounding):

| Metric | Measured Result (`N = 20`) |
| :--- | :--- |
| **Recall@10** | `1.0000` (`20 / 20`) |
| **Citation Accuracy** | `1.0000` (`200 / 200` verbatim verified) |
| **Latency (Mean)** | `19.215s` |
| **Latency (p50 / p95)** | `20.559s` / `22.967s` |

Reproduce locally:

```bash
python -m backend.eval.evaluate --mode corpus --limit 20
python -m backend.eval.evaluate --mode live --limit 20
```

> Note on `--mode live`: Without `OPENALEX_API_KEY` or `SEMANTIC_SCHOLAR_API_KEY`, anonymous OpenAlex and Semantic Scholar endpoints return HTTP `429` under load; the pipeline records those sources as degraded and completes using arXiv, PubMed, Crossref, and Web.
