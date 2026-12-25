import hashlib
import io
import uuid

import pytest

from backend.app.infrastructure.db.models import DBNotebook, DBWorkPassage
from backend.app.infrastructure.vector.chunker import chunk_text, count_tokens
from backend.app.infrastructure.vector.qdrant_store import EMBEDDING_DIM, QdrantVectorStore
from backend.app.utils.document_parsers import DocumentParser


def _deterministic_embed(texts):
    vecs = []
    for text in texts:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        raw = [((digest[i % len(digest)] / 255.0) - 0.5) for i in range(EMBEDDING_DIM)]
        norm = sum(x * x for x in raw) ** 0.5 or 1.0
        vecs.append([x / norm for x in raw])
    return vecs


def test_chunk_text_respects_token_bounds():
    text = ("Retrieval augmented validation compares scientific papers across method and dataset axes. " * 40).strip()
    chunks = chunk_text(text, max_tokens=120, overlap_tokens=20)
    assert len(chunks) >= 3
    for i, ch in enumerate(chunks):
        assert ch["chunk_index"] == i
        assert ch["token_count"] <= 125
        assert count_tokens(ch["text"]) > 0


def test_project_2d_coords():
    coords = QdrantVectorStore.project_2d_coords([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.5, 0.5, 0.0]])
    assert len(coords) == 3
    for x, y in coords:
        assert -1.0 <= x <= 1.0
        assert -1.0 <= y <= 1.0


@pytest.mark.asyncio
async def test_qdrant_user_and_notebook_isolation(monkeypatch):
    store = QdrantVectorStore(in_memory=True)
    monkeypatch.setattr(store, "embed_texts_sync", _deterministic_embed)
    monkeypatch.setattr(store, "rerank_sync", lambda q, docs, k: [(i, 0.9 - i * 0.1) for i in range(min(k, len(docs)))])

    await store.upsert_passages(
        user_id="user-a",
        notebook_id="nb-1",
        passages=[
            {
                "id": str(uuid.uuid4()),
                "doc_id": "work:1",
                "source_scope": "abstract",
                "source_title": "Paper Alpha",
                "chunk_index": 0,
                "passage_text": "Transformer pruning reduces inference latency.",
            }
        ],
    )
    await store.upsert_passages(
        user_id="user-b",
        notebook_id="nb-1",
        passages=[
            {
                "id": str(uuid.uuid4()),
                "doc_id": "work:2",
                "source_scope": "full_text",
                "source_title": "Paper Beta",
                "chunk_index": 0,
                "passage_text": "Secret user B clinical trial data.",
            }
        ],
    )

    res_a = await store.search_passages("user-a", "nb-1", "inference latency", top_k=5)
    assert len(res_a) == 1
    assert res_a[0]["source_title"] == "Paper Alpha"
    assert res_a[0]["source_scope"] == "abstract"

    res_wrong_nb = await store.search_passages("user-a", "nb-2", "inference latency", top_k=5)
    assert res_wrong_nb == []


def test_pdf_upload_dedup_toggle_and_delete(test_client, db_session, auth_headers, monkeypatch):
    from backend.app.infrastructure.vector import qdrant_store as qs_mod

    monkeypatch.setattr(qs_mod.vector_store, "_in_memory", True)
    monkeypatch.setattr(qs_mod.vector_store, "_client", None)
    monkeypatch.setattr(qs_mod.vector_store, "embed_texts_sync", _deterministic_embed)
    monkeypatch.setattr(qs_mod.vector_store, "rerank_sync", lambda q, docs, k: [(0, 0.95)])
    monkeypatch.setattr(DocumentParser, "parse_pdf", staticmethod(lambda b: "Empirical evaluation on GLUE benchmark shows 92% accuracy."))

    me = test_client.get("/api/auth/me", headers=auth_headers).json()
    nb1 = DBNotebook(id="nb-1", user_id=me["id"], title="Notebook 1", raw_idea="Idea 1")
    nb2 = DBNotebook(id="nb-2", user_id=me["id"], title="Notebook 2", raw_idea="Idea 2")
    db_session.add_all([nb1, nb2])
    db_session.commit()

    fake_pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"

    res1 = test_client.post(
        "/api/notebooks/nb-1/pdfs",
        files={"file": ("paper.pdf", io.BytesIO(fake_pdf), "application/pdf")},
        headers=auth_headers,
    )
    assert res1.status_code == 201
    p1 = res1.json()
    assert p1["reused"] is False
    assert p1["chunk_count"] >= 1

    res2 = test_client.post(
        "/api/notebooks/nb-2/pdfs",
        files={"file": ("paper_copy.pdf", io.BytesIO(fake_pdf), "application/pdf")},
        headers=auth_headers,
    )
    assert res2.status_code == 201
    assert res2.json()["reused"] is True

    toggle_res = test_client.patch(
        f"/api/notebooks/nb-1/pdfs/{p1['id']}",
        json={"selected": False},
        headers=auth_headers,
    )
    assert toggle_res.status_code == 200
    assert toggle_res.json()["selected"] is False

    del_res = test_client.delete(f"/api/notebooks/nb-1/pdfs/{p1['id']}", headers=auth_headers)
    assert del_res.status_code == 204
    assert db_session.query(DBWorkPassage).filter(DBWorkPassage.pdf_id == p1["id"]).count() == 0
