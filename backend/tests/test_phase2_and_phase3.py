from backend.app.infrastructure.db.models import (
    DBCandidateWork,
    DBIdeaSpec,
    DBNotebook,
    DBResearchGap,
)


def test_phase2_methodology_and_phase3_studio_endpoints(test_client, db_session):
    reg = test_client.post(
        "/api/auth/register",
        json={"email": "phase23@intellex.dev", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["id"]

    log = test_client.post(
        "/api/auth/login",
        json={"email": "phase23@intellex.dev", "password": "StrongPassword123!"},
    )
    assert log.status_code == 200

    nb = DBNotebook(
        user_id=user_id,
        title="CNN Tabular Sepsis Study",
        raw_idea="Use CNN on tabular MIMIC-IV EHR data for sepsis detection.",
        status="COMPLETED",
    )
    db_session.add(nb)
    db_session.flush()

    spec = DBIdeaSpec(
        notebook_id=nb.id,
        problem="Early sepsis prediction",
        method="Convolutional Neural Network (CNN) with accuracy metric",
        data="Tabular MIMIC-IV EHR records",
        domain="Clinical ICU",
    )
    w1 = DBCandidateWork(
        notebook_id=nb.id,
        canonical_id="doi:10.1000/p1",
        title="XGBoost for Tabular Sepsis",
        authors=["Alice Smith"],
        year="2024",
        venue="JAMIA",
        source_provider="openalex",
        doi="10.1000/p1",
        abstract_text="We propose XGBoost on MIMIC-IV and achieve 90.2% AUROC, outperforming baselines on MIMIC-IV.",
        full_text="Code is available at github.com/example/sepsis with seed 42 and learning rate 0.01.",
        has_full_text=True,
        is_top_10=True,
    )
    w2 = DBCandidateWork(
        notebook_id=nb.id,
        canonical_id="doi:10.1000/p2",
        title="Limitations of CNN on EHR",
        authors=["Bob Lee"],
        year="2023",
        venue="NeurIPS",
        source_provider="arxiv",
        doi="10.1000/p2",
        abstract_text="CNN models underperform on AUROC for MIMIC-IV tabular EHR data. However, dataset size is small.",
        is_top_10=True,
    )
    db_session.add_all([spec, w1, w2])
    db_session.flush()
    gap = DBResearchGap(
        notebook_id=nb.id,
        title="Dataset generalization across hospitals",
        description="Most studies evaluate only on single-center MIMIC-IV cohorts.",
        supporting_work_ids=[w1.id],
        cited_quote="evaluate only on single-center cohorts",
        source_scope="abstract",
        verified=True,
    )
    db_session.add(gap)
    db_session.commit()
    nb_id = nb.id

    # Phase 2: Methodology, Gap Classification, Novelty, Reproducibility
    m_res = test_client.get(f"/api/notebooks/{nb_id}/methodology")
    assert m_res.status_code == 200
    m_body = m_res.json()
    assert m_body["classified_gaps"][0]["gap_type"] == "Dataset"
    assert m_body["classified_gaps"][0]["evidence_status"] == "evidence_backed_gap"
    assert len(m_body["novelty_assessment"]["components"]) == 4
    assert any(f["id"] == "modality_cnn_tabular" for f in m_body["methodology_assistant"]["critic_flags"])
    assert len(m_body["methodology_assistant"]["experiment_plan"]) == 6
    assert len(m_body["methodology_assistant"]["reproducibility_audit"]) == 1

    # Phase 3: Contradictions, Annotations, Literature Review, Citations, Draft Verifier, Memory
    ins_res = test_client.get(f"/api/notebooks/{nb_id}/studio/insights")
    assert ins_res.status_code == 200
    assert len(ins_res.json()["contradictions"]) >= 1
    assert len(ins_res.json()["annotations"]) >= 1

    lit_res = test_client.post(f"/api/notebooks/{nb_id}/studio/literature-review")
    assert lit_res.status_code == 200
    assert "markdown" in lit_res.json()

    bib_res = test_client.post(f"/api/notebooks/{nb_id}/studio/format-citations", json={"style": "bibtex"})
    assert bib_res.status_code == 200
    assert "@article{" in bib_res.json()["citations"][0]["formatted"]

    ver_res = test_client.post(
        f"/api/notebooks/{nb_id}/studio/verify-draft",
        json={"draft_text": "XGBoost achieved 90.2% AUROC on MIMIC-IV. Unknown paper 10.9999/fake claims 99%."},
    )
    assert ver_res.status_code == 200
    assert len(ver_res.json()["sentence_checks"]) == 2
    assert ver_res.json()["sentence_checks"][1]["verdict"] == "UNVERIFIABLE_CITATION"

    claims_res = test_client.get(f"/api/notebooks/{nb_id}/claims")
    assert claims_res.status_code == 200
    assert len(claims_res.json()["claims"]) >= 2
    assert len(claims_res.json()["claims"][0]["evidence"]) >= 1

    mem_create = test_client.post(
        f"/api/notebooks/{nb_id}/memory",
        json={"memory_type": "decision", "content": "Rejected CNN in favor of XGBoost baseline."},
    )
    assert mem_create.status_code == 201
    mem_id = mem_create.json()["id"]
    mem_list = test_client.get(f"/api/notebooks/{nb_id}/memory")
    assert mem_list.status_code == 200
    assert len(mem_list.json()["items"]) == 1
    mem_del = test_client.delete(f"/api/notebooks/{nb_id}/memory/{mem_id}")
    assert mem_del.status_code == 204
