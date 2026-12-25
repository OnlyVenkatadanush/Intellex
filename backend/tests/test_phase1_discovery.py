from backend.app.infrastructure.db.models import DBCandidateWork, DBNotebook
from backend.app.services.discovery_service import compute_source_reliability


def test_discovery_endpoints_and_retraction_reliability(test_client, db_session):
    reg = test_client.post(
        "/api/auth/register",
        json={"email": "disc_user@intellex.dev", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["id"]

    log = test_client.post(
        "/api/auth/login",
        json={"email": "disc_user@intellex.dev", "password": "StrongPassword123!"},
    )
    assert log.status_code == 200

    nb = DBNotebook(
        user_id=user_id,
        title="Discovery Test Notebook",
        raw_idea="Hybrid retrieval with BGE embeddings and MiniLM reranking on PubMedQA",
        status="COMPLETED",
    )
    db_session.add(nb)
    db_session.flush()

    w1 = DBCandidateWork(
        notebook_id=nb.id,
        canonical_id="doi:10.1000/a",
        title="Transformer Reranking for PubMedQA",
        authors=["Alice", "Bob"],
        year="2023",
        venue="ACL",
        source_provider="openalex",
        doi="10.1000/a",
        abstract_text=(
            "We propose a cross-encoder MiniLM reranker over PubMedQA with 1,000 samples. "
            "Our method achieves 91.5% recall@10. However, latency increases on long documents."
        ),
        is_top_10=True,
        similarity_score=0.88,
        rerank_score=0.92,
    )
    w2 = DBCandidateWork(
        notebook_id=nb.id,
        canonical_id="doi:10.1000/b",
        title="BM25 Baseline for Scientific Retrieval",
        authors=["Carol"],
        year="2019",
        venue="SIGIR",
        source_provider="crossref",
        doi="10.1000/b",
        abstract_text="We evaluate BM25 on BEIR and achieve 0.74 nDCG.",
        is_top_10=True,
        similarity_score=0.71,
        rerank_score=0.75,
    )
    db_session.add_all([w1, w2])
    db_session.commit()
    nb_id = nb.id
    retracted_score = compute_source_reliability(w1, {"is_retracted": True, "cited_by_count": 100})
    assert retracted_score["is_retracted"] is True
    assert retracted_score["reliability_score"] == 0.0
    assert retracted_score["alert"] is not None

    res = test_client.get(f"/api/notebooks/{nb_id}/discovery")
    assert res.status_code == 200
    body = res.json()
    assert body["work_count"] == 2
    assert len(body["knowledge_graph"]["nodes"]) >= 4
    assert len(body["timeline"]["buckets"]) == 2
    assert len(body["comparison_matrix"]) == 2
    assert body["comparison_matrix"][0]["algorithms"]["value"] != "not reported"
    assert len(body["reliability_report"]) == 2
