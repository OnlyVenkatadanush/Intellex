import asyncio
import math
import uuid
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import structlog
from qdrant_client import QdrantClient, models

from backend.app.config import settings

logger = structlog.get_logger(__name__)

EMBEDDING_DIM = 384


class QdrantVectorStore:
    def __init__(self, url: Optional[str] = None, collection_name: Optional[str] = None, in_memory: bool = False):
        self.url = url or settings.QDRANT_URL
        self.collection_name = collection_name or settings.QDRANT_COLLECTION
        self._in_memory = in_memory or settings.ENVIRONMENT.lower() == "test"
        self._client: Optional[QdrantClient] = None
        self._embedder = None
        self._reranker = None

    def _get_client(self) -> QdrantClient:
        if self._client is None:
            if self._in_memory:
                self._client = QdrantClient(location=":memory:")
            else:
                try:
                    client = QdrantClient(url=self.url, timeout=5.0)
                    client.get_collections()
                    self._client = client
                except Exception as exc:
                    logger.warning("qdrant_remote_unavailable_using_memory", error=str(exc))
                    self._client = QdrantClient(location=":memory:")
                    self._in_memory = True
            self._ensure_collection(self._client)
        return self._client

    def _ensure_collection(self, client: QdrantClient) -> None:
        if not client.collection_exists(self.collection_name):
            client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(size=EMBEDDING_DIM, distance=models.Distance.COSINE),
            )
            if not self._in_memory:
                for field in ("user_id", "notebook_id", "doc_id", "source_scope"):
                    client.create_payload_index(
                        collection_name=self.collection_name,
                        field_name=field,
                        field_schema=models.PayloadSchemaType.KEYWORD,
                    )

    def _get_embedder(self):
        if self._embedder is None:
            from fastembed import TextEmbedding

            self._embedder = TextEmbedding(model_name=settings.EMBEDDING_MODEL)
        return self._embedder

    def _get_reranker(self):
        if self._reranker is None and settings.RERANK_MODEL:
            try:
                from fastembed.rerank.cross_encoder import TextCrossEncoder

                self._reranker = TextCrossEncoder(model_name=settings.RERANK_MODEL)
            except Exception as exc:
                logger.warning("reranker_unavailable", error=str(exc))
                self._reranker = False
        return self._reranker if self._reranker is not False else None

    def embed_texts_sync(self, texts: Sequence[str]) -> List[List[float]]:
        if not texts:
            return []
        embedder = self._get_embedder()
        return [vec.tolist() for vec in embedder.embed(list(texts))]

    async def embed_texts(self, texts: Sequence[str]) -> List[List[float]]:
        return await asyncio.to_thread(self.embed_texts_sync, texts)

    def rerank_sync(self, query: str, docs: Sequence[str], top_k: int) -> List[tuple[int, float]]:
        if not docs:
            return []
        reranker = self._get_reranker()
        if reranker is None:
            return [(idx, 0.0) for idx in range(min(top_k, len(docs)))]
        scores = list(reranker.rerank(query, list(docs)))
        indexed = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
        return [(idx, float(1.0 / (1.0 + math.exp(-float(score))))) for idx, score in indexed[:top_k]]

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
        vectors = await self.embed_texts(texts)

        points: List[models.PointStruct] = []
        for p, vec in zip(passages, vectors):
            point_id = p.get("id") or str(uuid.uuid4())
            payload = {
                "passage_id": point_id,
                "user_id": user_id,
                "notebook_id": notebook_id,
                "doc_id": p.get("doc_id", ""),
                "work_id": p.get("work_id", ""),
                "pdf_id": p.get("pdf_id", ""),
                "source_scope": p.get("source_scope", "abstract"),
                "source_title": p.get("source_title", ""),
                "source_url": p.get("source_url", ""),
                "chunk_index": int(p.get("chunk_index", 0)),
                "text": p["passage_text"],
            }
            points.append(models.PointStruct(id=point_id, vector=vec, payload=payload))

        def _upsert():
            client = self._get_client()
            for start in range(0, len(points), 64):
                client.upsert(collection_name=self.collection_name, points=points[start : start + 64])

        await asyncio.to_thread(_upsert)
        return len(points)

    async def search_passages(
        self,
        user_id: str,
        notebook_id: str,
        query: str,
        top_k: int = 8,
        doc_ids: Optional[List[str]] = None,
        source_scopes: Optional[List[str]] = None,
        rerank: bool = True,
    ) -> List[Dict[str, Any]]:
        query_vec = (await self.embed_texts([query]))[0]
        must_conditions: List[models.Condition] = [
            models.FieldCondition(key="user_id", match=models.MatchValue(value=user_id)),
            models.FieldCondition(key="notebook_id", match=models.MatchValue(value=notebook_id)),
        ]
        if doc_ids:
            must_conditions.append(models.FieldCondition(key="doc_id", match=models.MatchAny(any=doc_ids)))
        if source_scopes:
            must_conditions.append(models.FieldCondition(key="source_scope", match=models.MatchAny(any=source_scopes)))

        q_filter = models.Filter(must=must_conditions)
        fetch_k = min(50, top_k * 3) if rerank else top_k

        def _query():
            client = self._get_client()
            return client.query_points(
                collection_name=self.collection_name,
                query=query_vec,
                query_filter=q_filter,
                limit=fetch_k,
                with_payload=True,
            ).points

        hits = await asyncio.to_thread(_query)
        if not hits:
            return []

        candidates = []
        for h in hits:
            payload = h.payload or {}
            candidates.append(
                {
                    "passage_id": payload.get("passage_id", str(h.id)),
                    "doc_id": payload.get("doc_id", ""),
                    "work_id": payload.get("work_id", ""),
                    "pdf_id": payload.get("pdf_id", ""),
                    "source_scope": payload.get("source_scope", "abstract"),
                    "source_title": payload.get("source_title", ""),
                    "source_url": payload.get("source_url", ""),
                    "chunk_index": int(payload.get("chunk_index", 0)),
                    "text": payload.get("text", ""),
                    "vector_score": float(h.score or 0.0),
                    "score": float(h.score or 0.0),
                }
            )

        if rerank and len(candidates) > 1:
            try:
                ranked = await self.rerank(query, [c["text"] for c in candidates], min(top_k, len(candidates)))
                reranked = []
                for idx, r_score in ranked:
                    item = dict(candidates[idx])
                    if r_score > 0.0:
                        item["score"] = round(r_score, 4)
                    reranked.append(item)
                return reranked[:top_k]
            except Exception as exc:
                logger.warning("rerank_fallback_to_vector", error=str(exc))

        return candidates[:top_k]

    async def delete_doc_vectors(self, user_id: str, notebook_id: str, doc_id: str) -> None:
        def _delete():
            client = self._get_client()
            client.delete(
                collection_name=self.collection_name,
                points_selector=models.FilterSelector(
                    filter=models.Filter(
                        must=[
                            models.FieldCondition(key="user_id", match=models.MatchValue(value=user_id)),
                            models.FieldCondition(key="notebook_id", match=models.MatchValue(value=notebook_id)),
                            models.FieldCondition(key="doc_id", match=models.MatchValue(value=doc_id)),
                        ]
                    )
                ),
            )

        await asyncio.to_thread(_delete)

    async def delete_notebook_vectors(self, user_id: str, notebook_id: str) -> None:
        def _delete():
            client = self._get_client()
            client.delete(
                collection_name=self.collection_name,
                points_selector=models.FilterSelector(
                    filter=models.Filter(
                        must=[
                            models.FieldCondition(key="user_id", match=models.MatchValue(value=user_id)),
                            models.FieldCondition(key="notebook_id", match=models.MatchValue(value=notebook_id)),
                        ]
                    )
                ),
            )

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


def _build_vector_store():
    backend = settings.VECTOR_BACKEND.lower()
    use_pinecone = (
        settings.ENVIRONMENT.lower() != "test"
        and bool(settings.PINECONE_API_KEY)
        and backend in ("auto", "pinecone")
    )
    if use_pinecone:
        from backend.app.infrastructure.vector.pinecone_store import PineconeVectorStore

        logger.info("vector_store_selected", backend="pinecone")
        return PineconeVectorStore()
    return QdrantVectorStore()


vector_store = _build_vector_store()
