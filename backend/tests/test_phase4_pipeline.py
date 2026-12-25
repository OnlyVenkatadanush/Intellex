import hashlib
import uuid
from unittest.mock import MagicMock

import pytest

from backend.app.infrastructure.db.models import DBIdeaSpec, DBNotebook
from backend.app.infrastructure.llm.manager import LLMManager
from backend.app.infrastructure.vector import qdrant_store as qs_mod
from backend.app.infrastructure.vector.qdrant_store import EMBEDDING_DIM
from backend.app.pipeline.validator_graph import (
    ComparisonBatchModel,
    ExtractedIdeaModel,
    PlanQueriesModel,
    ReportSynthesisModel,
    SingleComparisonModel,
    run_validation_pipeline,
)
from backend.app.utils.search_tools import SearchTools


def _fake_embed(texts):
    vecs = []
    for text in texts:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        raw = [((digest[i % len(digest)] / 255.0) - 0.5) for i in range(EMBEDDING_DIM)]
        norm = sum(x * x for x in raw) ** 0.5 or 1.0
        vecs.append([x / norm for x in raw])
    return vecs


def _patch_vector_store(monkeypatch):
    monkeypatch.setattr(qs_mod.vector_store, "_in_memory", True)
    monkeypatch.setattr(qs_mod.vector_store, "_client", None)
    monkeypatch.setattr(qs_mod.vector_store, "embed_texts_sync", _fake_embed)
    monkeypatch.setattr(qs_mod.vector_store, "rerank_sync", lambda q, docs, k: [(i, 0.9 - i * 0.05) for i in range(min(k, len(docs)))])


def test_create_notebook_and_edit_idea_spec(test_client, auth_headers, monkeypatch):
    monkeypatch.setattr(LLMManager, "get_provider", MagicMock(side_effect=RuntimeError("offline")))
    res = test_client.post(
        "/api/notebooks",
        json={"raw_idea": "Using graph neural networks with clinical EHR time-series to predict sepsis onset."},
        headers=auth_headers,
    )
    assert res.status_code == 201
    nb = res.json()
    assert nb["status"] == "DRAFT"
    assert nb["idea_spec"]["problem"]

    edit = test_client.patch(
        f"/api/notebooks/{nb['id']}/idea",
        json={
            "title": "GNN Sepsis Early Warning",
            "problem": "Predict ICU sepsis 6 hours before onset",
            "method": "Temporal Graph Attention Network",
            "data": "MIMIC-IV EHR time-series",
            "domain": "Clinical Critical Care",
        },
        headers=auth_headers,
    )
    assert edit.status_code == 200
    updated = edit.json()
    assert updated["title"] == "GNN Sepsis Early Warning"
    assert updated["idea_spec"]["method"] == "Temporal Graph Attention Network"
    assert updated["status"] == "READY"


@pytest.mark.asyncio
async def test_langgraph_retry_weak_claims_max_2(db_session, monkeypatch):
    _patch_vector_store(monkeypatch)
    real_abstract = (
        "We introduce a temporal graph neural network evaluated on MIMIC-IV ICU stays "
        "to predict sepsis onset six hours prior to clinical criteria."
    )
    fake_works = [
        {
            "title": "Temporal GNN for Sepsis Prediction",
            "url": "https://arxiv.org/abs/2501.00001",
            "doi": "10.1000/sepsis1",
            "abstract_text": real_abstract,
            "content": real_abstract,
            "source_provider": "arxiv",
            "year": "2025",
            "venue": "arXiv",
            "authors": ["J. Doe"],
        }
    ]
    monkeypatch.setattr(
        SearchTools,
        "parallel_search",
        staticmethod(lambda q, max_per_source=5: _async_val((fake_works, {"arxiv": {"status": "ok", "count": 1, "errors": []}}))),
    )
    monkeypatch.setattr(SearchTools, "enrich_full_text", staticmethod(lambda w, max_fetch=10: _async_val(w)))

    compare_calls = {"n": 0}

    class ScriptedProvider:
        async def generate_structured(self, prompt, system_prompt, response_model, temperature=0.2):
            if response_model is PlanQueriesModel:
                return PlanQueriesModel(queries=["sepsis temporal graph neural network MIMIC-IV"])
            if response_model is ComparisonBatchModel:
                compare_calls["n"] += 1
                work_id = prompt.split("WORK_ID=")[1].split(" ")[0]
                pid = prompt.split("[PASSAGE_ID=")[1].split(" ")[0]
                quote = (
                    "We introduce a temporal graph neural network evaluated on MIMIC-IV ICU stays"
                    if compare_calls["n"] >= 3
                    else "Fabricated hallucinated sentence not present in passage."
                )
                return ComparisonBatchModel(
                    comparisons=[
                        SingleComparisonModel(
                            work_id=work_id,
                            problem_match="same",
                            problem_rationale="Both target early sepsis prediction.",
                            method_match="same",
                            method_rationale="Both use temporal GNNs.",
                            data_match="same",
                            data_rationale="Both use MIMIC-IV.",
                            domain_match="same",
                            domain_rationale="Clinical ICU.",
                            cited_passage_id=pid,
                            cited_quote=quote,
                        )
                    ]
                )
            if response_model is ReportSynthesisModel:
                return ReportSynthesisModel(summary="Matched 1 prior work on MIMIC-IV.", gaps=[], refined_topics=[])
            return ExtractedIdeaModel(
                title="Sepsis GNN",
                problem="Predict sepsis",
                method="Temporal GNN",
                data="MIMIC-IV",
                domain="Healthcare",
                search_queries=["sepsis GNN"],
            )

    monkeypatch.setattr(LLMManager, "get_provider", MagicMock(return_value=ScriptedProvider()))

    from backend.app.infrastructure.db.models import DBUser

    user = DBUser(id="u1", email="u1@test.dev", role="Researcher")
    nb = DBNotebook(id="nb-retry", user_id="u1", title="Sepsis GNN", raw_idea="Predict sepsis with GNN", status="READY")
    db_session.add_all([user, nb])
    db_session.commit()

    state = await run_validation_pipeline(
        notebook_id="nb-retry",
        user_id="u1",
        raw_idea="Predict sepsis with GNN",
        idea_spec={"title": "Sepsis GNN", "problem": "Predict sepsis", "method": "GNN", "data": "MIMIC-IV", "domain": "ICU"},
        db=db_session,
    )
    assert compare_calls["n"] == 3
    assert state["retry_count"] == 2
    comp = list(state["comparisons"].values())[0]
    assert comp["verified"] is True
    assert comp["source_scope"] == "abstract"


@pytest.mark.asyncio
async def test_no_close_match_never_claims_novel(db_session, monkeypatch):
    _patch_vector_store(monkeypatch)
    monkeypatch.setattr(
        SearchTools,
        "parallel_search",
        staticmethod(lambda q, max_per_source=5: _async_val(([], {"arxiv": {"status": "ok", "count": 0, "errors": []}}))),
    )
    monkeypatch.setattr(SearchTools, "enrich_full_text", staticmethod(lambda w, max_fetch=10: _async_val(w)))
    monkeypatch.setattr(LLMManager, "get_provider", MagicMock(side_effect=RuntimeError("offline")))

    from backend.app.infrastructure.db.models import DBUser

    db_session.add(DBUser(id="u2", email="u2@test.dev", role="Researcher"))
    nb = DBNotebook(id="nb-empty", user_id="u2", title="Rare Idea", raw_idea="Rare quantum biology hypothesis", status="READY")
    db_session.add(nb)
    db_session.commit()

    state = await run_validation_pipeline(
        notebook_id="nb-empty",
        user_id="u2",
        raw_idea="Rare quantum biology hypothesis",
        idea_spec={"title": "Rare Idea", "problem": "Rare problem", "method": "Quantum", "data": "None", "domain": "Bio"},
        db=db_session,
    )
    assert state["no_close_match"] is True
    assert "No close match was found in the searched sources" in state["report_summary"]
    assert "is new" not in state["report_summary"].lower()
    assert len(state["refined_topics"]) == 3


def test_notebook_isolation_and_cited_chat(test_client, db_session, auth_headers, monkeypatch):
    _patch_vector_store(monkeypatch)
    monkeypatch.setattr(LLMManager, "get_provider", MagicMock(side_effect=RuntimeError("offline")))

    me = test_client.get("/api/auth/me", headers=auth_headers).json()
    nb = DBNotebook(id="nb-chat", user_id=me["id"], title="Chat NB", raw_idea="Test idea", status="COMPLETED")
    db_session.add(nb)
    db_session.add(DBIdeaSpec(id=str(uuid.uuid4()), notebook_id="nb-chat", problem="P", method="M", data="D", domain="Dom"))
    db_session.commit()

    chat_res = test_client.post(
        "/api/notebooks/nb-chat/chat",
        json={"message": "What does the matched paper say?"},
        headers=auth_headers,
    )
    assert chat_res.status_code == 200
    assert "event: sources" in chat_res.text

    test_client.post("/api/auth/register", json={"email": "other2@intellex.dev", "password": "Password123!"})
    login2 = test_client.post("/api/auth/login", json={"email": "other2@intellex.dev", "password": "Password123!"})
    headers2 = {"Authorization": f"Bearer {login2.json()['access_token']}"}
    assert test_client.get("/api/notebooks/nb-chat", headers=headers2).status_code == 404
    assert test_client.post("/api/notebooks/nb-chat/chat", json={"message": "hi"}, headers=headers2).status_code == 404


def test_demo_endpoint(test_client):
    res = test_client.get("/api/demo")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "COMPLETED"
    assert len(data["closest_works"]) >= 1
    assert len(data["refined_topics"]) == 3


async def _async_val(val):
    return val
