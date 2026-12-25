import asyncio
import json
from dataclasses import dataclass
from typing import List

from backend.app.services.discovery_service import _extract_structured_paper_fields
from backend.app.services.integrity_engine import IntegrityEngine
from backend.app.services.studio_service import detect_cross_paper_contradictions


@dataclass
class _MockWork:
    id: str
    title: str
    abstract_text: str
    full_text: str = ""
    year: str = "2024"


def eval_integrity() -> dict:
    cases = [
        ("BGE-small achieved 92.4% recall@10 on PubMedQA.", "We find BGE-small achieved 92.4% recall@10 on PubMedQA.", "BGE-small achieved 92.4% recall@10", True),
        ("BGE-small achieved 98.1% recall@10 on PubMedQA.", "We find BGE-small achieved 92.4% recall@10 on PubMedQA.", None, False),
        ("LSTM outperforms Transformer on MIMIC-IV.", "Transformer outperforms LSTM on MIMIC-IV.", None, False),
        ("CNN does not improve AUROC on tabular data.", "CNN improves AUROC on tabular data.", None, False),
        ("MiniLM reranking improved nDCG@10 by 8.5%.", "Experiments show MiniLM reranking improved nDCG@10 by 8.5%.", "MiniLM reranking improved nDCG@10 by 8.5%", True),
        ("Unrelated claim about quantum computing.", "Clinical sepsis prediction on MIMIC-IV.", None, False),
        ("Random forest achieved 88.0% F1 on BEIR.", "Random forest achieved 88.0% F1 on BEIR.", "Random forest achieved 88.0% F1 on BEIR", True),
        ("Random forest achieved 88.0% F1 on BEIR.", "Random forest achieved 72.0% F1 on BEIR.", None, False),
    ]
    tp = fp = fn = tn = 0
    for claim, passage, quote, expected_supported in cases:
        v = IntegrityEngine.verify_claim_against_passage(claim, passage, quoted_span=quote)
        pred_supported = v.verdict == "SUPPORTED"
        if pred_supported and expected_supported:
            tp += 1
        elif pred_supported and not expected_supported:
            fp += 1
        elif not pred_supported and expected_supported:
            fn += 1
        else:
            tn += 1
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * prec * rec / max(1e-9, prec + rec)
    return {"total": len(cases), "precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3)}


def eval_contradictions() -> dict:
    pairs = []
    for i in range(15):
        pairs.append((
            f"XGBoost outperforms CNN on AUROC for MIMIC-IV cohort {i}.",
            f"CNN underperforms on AUROC for MIMIC-IV cohort {i}.",
            True,
        ))
    for i in range(15):
        pairs.append((
            f"XGBoost outperforms CNN on AUROC for MIMIC-IV cohort {i}.",
            f"BERT achieves lower latency on PubMedQA benchmark {i}.",
            False,
        ))

    tp = fp = fn = 0
    for idx, (a, b, expected) in enumerate(pairs):
        w1 = _MockWork(id=f"a{idx}", title=f"A{idx}", abstract_text=a)
        w2 = _MockWork(id=f"b{idx}", title=f"B{idx}", abstract_text=b)
        found = len(detect_cross_paper_contradictions([w1, w2])) > 0
        if found and expected:
            tp += 1
        elif found and not expected:
            fp += 1
        elif not found and expected:
            fn += 1
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    return {"total_pairs": len(pairs), "precision": round(prec, 3), "recall": round(rec, 3)}


async def eval_matrix() -> dict:
    sample_works: List[_MockWork] = [
        _MockWork(
            id=f"m{i}",
            title=f"Paper {i}",
            abstract_text=(
                "We propose a Cross-Encoder MiniLM pipeline over PubMedQA with 1,000 samples. "
                "Our method achieves 91.5% recall@10. However, latency increases on long documents."
            ),
        )
        for i in range(20)
    ]
    correct = 0
    total_fields = 0
    for w in sample_works:
        ext = await _extract_structured_paper_fields(w)
        total_fields += 4
        if ext.get("objective") != "not reported":
            correct += 1
        if ext.get("algorithms"):
            correct += 1
        if ext.get("metrics"):
            correct += 1
        if ext.get("limitations") != "not reported":
            correct += 1
    return {"papers": len(sample_works), "field_accuracy": round(correct / max(1, total_fields), 3)}


if __name__ == "__main__":
    report = {
        "integrity": eval_integrity(),
        "contradictions": eval_contradictions(),
        "matrix": asyncio.run(eval_matrix()),
    }
    print(json.dumps(report, indent=2))
