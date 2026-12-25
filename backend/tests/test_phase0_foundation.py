import os
import subprocess
import sys
import tempfile

from sqlalchemy import create_engine, inspect

from backend.app.services.integrity_engine import IntegrityEngine


def test_integrity_engine_true_verbatim_and_numeric():
    passage = (
        "Our hybrid retrieval pipeline achieved 92.4% recall@10 on the PubMedQA benchmark "
        "using BGE-small embeddings and cross-encoder reranking."
    )
    claim = "The hybrid retrieval pipeline achieved 92.4% recall@10 on PubMedQA."
    verdict = IntegrityEngine.verify_claim_against_passage(
        claim=claim,
        passage_text=passage,
        quoted_span="achieved 92.4% recall@10 on the PubMedQA benchmark",
        claimed_metadata={"doi": "10.1234/test", "year": "2025"},
        source_metadata={"doi": "10.1234/test", "year": "2025"},
    )
    assert verdict.verdict == "SUPPORTED"
    assert verdict.verbatim_match is True
    assert verdict.numeric_consistent is True
    assert verdict.metadata_match is True

    # Paraphrase without exact quote must NOT mark verbatim_match=True
    paraphrase = IntegrityEngine.verify_claim_against_passage(
        claim="BGE-small embeddings and cross-encoder reranking achieved 92.4% recall@10 on PubMedQA.",
        passage_text=passage,
    )
    assert paraphrase.verbatim_match is False
    assert paraphrase.verdict == "PARTIAL"


def test_integrity_engine_flags_negation_direction_and_metadata_mismatch():
    passage = "Transformer models outperform LSTM baselines on MIMIC-IV."
    reversed_dir = IntegrityEngine.verify_claim_against_passage(
        claim="LSTM outperforms Transformer on MIMIC-IV.",
        passage_text=passage,
    )
    assert reversed_dir.polarity_consistent is False
    assert reversed_dir.verdict == "CONTRADICTED"

    negated = IntegrityEngine.verify_claim_against_passage(
        claim="Transformer models do not outperform LSTM baselines on MIMIC-IV.",
        passage_text=passage,
    )
    assert negated.polarity_consistent is False
    assert negated.verdict == "CONTRADICTED"

    verdict_meta = IntegrityEngine.verify_claim_against_passage(
        claim="Transformer models outperform LSTM baselines on MIMIC-IV.",
        passage_text=passage,
        claimed_metadata={"doi": "10.1000/wrong", "year": "2024"},
        source_metadata={"doi": "10.1000/right", "year": "2025"},
    )
    assert verdict_meta.metadata_match is False
    assert verdict_meta.verdict == "METADATA_MISMATCH"


def test_integrity_engine_empty_passage_unsupported():
    verdict = IntegrityEngine.verify_claim_against_passage("Any claim", "")
    assert verdict.verdict == "UNSUPPORTED"
    assert verdict.score == 0.0


def test_alembic_upgrade_head_creates_phase0_tables():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "phase0_mig.db")
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path}"
        env["ENVIRONMENT"] = "test"
        proc = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr

        engine = create_engine(f"sqlite:///{db_path}")
        try:
            tables = set(inspect(engine).get_table_names())
            nb_cols = {c["name"] for c in inspect(engine).get_columns("notebooks")}
        finally:
            engine.dispose()
        assert {"entities", "claims", "evidence", "graph_edges", "research_memories"}.issubset(tables)
        assert "discovery_cache" in nb_cols
