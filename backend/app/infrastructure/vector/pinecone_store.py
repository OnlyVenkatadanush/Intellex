import asyncio
import uuid
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import structlog

from backend.app.config import settings

logger = structlog.get_logger(__name__)

PINECONE_EMBED_MODEL = "multilingual-e5-large"
PINECONE_RERANK_MODEL = "bge-reranker-v2-m3"
PINECONE_DIM = 1024


class PineconeVectorStore:
    """Zero-local-RAM vector store backed by Pinecone Serverless + hosted inference."""

    def __init__(self, api_key: Optional[str] = None, index_name: Optional[str] = None):
        self.api_key = api_key or settings.PINECONE_API_KEY
        self.index_name = index_name or settings.PINECONE_INDEX_NAME
        self._pc = None
        self._index = None

    def _get_pc(self):
        if self._pc is None:
            from pinecone import Pinecone

            self._pc = Pinecone(api_key=self.api_key)
        return self._pc

    def _get_index(self):
        if self._index is None:
            from pinecone import ServerlessSpec

            pc = self._get_pc()
            existing = [idx.name for idx in pc.list_indexes()]
            if self.index_name not in existing:
                pc.create_index(
                    name=self.index_name,
                    dimension=PINECONE_DIM,
                    metric="cosine",
                    spec=ServerlessSpec(cloud="aws", region="us-east-1"),
                )
            self._index = pc.Index(self.index_name)
        return self._index

    def embed_texts_sync(self, texts: Sequence[str], input_type: str = "passage") -> List[List[float]]:
        if not texts:
            return []
        pc = self._get_pc()
        vectors: List[List[float]] = []
        batch_size = 90
        text_list = list(texts)
        for i in range(0, len(text_list), batch_size):
            batch = text_list[i : i + batch_size]
            res = pc.inference.embed(
                model=PINECONE_EMBED_MODEL,
                inputs=batch,
                parameters={"input_type": input_type, "truncate": "END"},
            )
            vectors.extend([list(item["values"]) for item in res.data])
        return vectors

    async def embed_texts(self, texts: Sequence[str], input_type: str = "passage") -> List[List[float]]:
        return await asyncio.to_thread(self.embed_texts_sync, texts, input_type)

    def rerank_sync(self, query: str, docs: Sequence[str], top_k: int) -> List[tuple[int, float]]:
        if not docs:
            return []
        pc = self._get_pc()
        res = pc.inference.rerank(
            model=PINECONE_RERANK_MODEL,
            query=query,
            documents=list(docs),
            top_n=min(top_k, len(docs)),
            return_documents=False,
        )
        return [(int(r.index), float(r.score)) for r in res.data]

    async def rerank(self, query: str, docs: Sequence[str], top_k: int) -> List[tuple[int, float]]:
        return await asyncio.to_thread(self.rerank_sync, query, docs, top_k)

    async def upsert_passages(
        self,
        user_id: str,
        notebook_id: str,
        passages: List[Dict[str, Any]],
    ) -> int:
        if not passages:
            return 0
        texts = [p["passage_text"] for p in passages]
        vectors = await self.embed_texts(texts, input_type="passage")

        records = []
        for p, vec in zip(passages, vectors):
            pid = p.get("id") or str(uuid.uuid4())
            records.append(
                {
                    "id": pid,
                    "values": vec,
                    "metadata": {
                        "passage_id": pid,
                        "user_id": user_id,
                        "notebook_id": notebook_id,
                        "doc_id": str(p.get("doc_id") or ""),
                        "work_id": str(p.get("work_id") or ""),
                        "pdf_id": str(p.get("pdf_id") or ""),
                        "source_scope": str(p.get("source_scope") or "abstract"),
                        "source_title": str(p.get("source_title") or "")[:300],
                        "source_url": str(p.get("source_url") or "")[:500],
                        "chunk_index": int(p.get("chunk_index") or 0),
                        "text": str(p.get("passage_text") or "")[:4000],
                    },
                }
            )

        def _upsert():
            index = self._get_index()
            for i in range(0, len(records), 100):
                index.upsert(vectors=records[i : i + 100], namespace=user_id)

        await asyncio.to_thread(_upsert)
        return len(records)

    async def search_passages(
        self,
        user_id: str,
        notebook_id: str,
        query: str,
        top_k: int = 10,
        doc_ids: Optional[List[str]] = None,
        source_scopes: Optional[List[str]] = None,
        rerank: bool = True,
    ) -> List[Dict[str, Any]]:
        q_vecs = await self.embed_texts([query], input_type="query")
        if not q_vecs:
            return []

        flt: Dict[str, Any] = {"notebook_id": {"$eq": notebook_id}}
        if doc_ids:
            flt["doc_id"] = {"$in": doc_ids}
        if source_scopes:
            flt["source_scope"] = {"$in": source_scopes}

        fetch_k = top_k * 3 if rerank else top_k

        def _query():
            index = self._get_index()
            return index.query(
                namespace=user_id,
                vector=q_vecs[0],
                top_k=fetch_k,
                filter=flt,
                include_metadata=True,
            )

        res = await asyncio.to_thread(_query)
        matches = res.get("matches", []) if isinstance(res, dict) else getattr(res, "matches", [])
        if not matches:
            return []

        docs = []
        for m in matches:
            meta = m.get("metadata", {}) if isinstance(m, dict) else getattr(m, "metadata", {}) or {}
            score = m.get("score", 0.0) if isinstance(m, dict) else getattr(m, "score", 0.0)
            docs.append({"meta": meta, "dense_score": float(score)})

        if rerank and len(docs) > 1:
            try:
                ranked = await self.rerank(query, [d["meta"].get("text", "") for d in docs], top_k=top_k)
                return [
                    {
                        **docs[idx]["meta"],
                        "score": rerank_score,
                        "dense_score": docs[idx]["dense_score"],
                    }
                    for idx, rerank_score in ranked
                ]
            except Exception as exc:
                logger.warning("pinecone_rerank_fallback", error=str(exc))

        return [{**d["meta"], "score": d["dense_score"], "dense_score": d["dense_score"]} for d in docs[:top_k]]

    async def delete_doc_vectors(self, user_id: str, notebook_id: str, doc_id: str) -> None:
        def _delete():
            index = self._get_index()
            index.delete(
                namespace=user_id,
                filter={"notebook_id": {"$eq": notebook_id}, "doc_id": {"$eq": doc_id}},
            )

        await asyncio.to_thread(_delete)

    async def delete_notebook_vectors(self, user_id: str, notebook_id: str) -> None:
        def _delete():
            index = self._get_index()
            index.delete(namespace=user_id, filter={"notebook_id": {"$eq": notebook_id}})

        await asyncio.to_thread(_delete)

    @staticmethod
    def project_2d_coords(vectors: List[List[float]]) -> List[tuple[float, float]]:
        if not vectors:
            return []
        mat = np.asarray(vectors, dtype=np.float64)
        if mat.shape[0] == 1:
            return [(0.0, 0.0)]
        centered = mat - mat.mean(axis=0, keepdims=True)
        _, _, vt = np.linalg.svd(centered, full_matrices=False)
        comps = centered @ vt[:2].T
        if comps.shape[1] == 1:
            comps = np.hstack([comps, np.zeros((comps.shape[0], 1))])
        max_abs = np.max(np.abs(comps)) or 1.0
        normed = comps / max_abs
        return [(round(float(row[0]), 4), round(float(row[1]), 4)) for row in normed]
