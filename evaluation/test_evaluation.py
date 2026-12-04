"""Clean offline tests for retrieval metrics, 60-item PDF dataset, and Ragas adapter."""

from __future__ import annotations

import asyncio
import math
from unittest.mock import MagicMock

import pytest
from pydantic import BaseModel

from evaluation.evaluate_rag import build_local_index, load_dataset, run_retrieval
from evaluation.metrics import (
    FastEmbedEmbeddings,
    GroqJudgeLLM,
    hit_rate_at_k,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    score_sample_with_ragas,
)


@pytest.fixture(scope="module")
def local_index():
    return build_local_index()


def test_retrieval_metric_formulas_and_edge_cases():
    retrieved = ["c1", "c2", "c3", "c4"]
    relevant = ["c2", "c4", "c5"]

    assert precision_at_k(retrieved, relevant, k=4) == pytest.approx(0.5)
    assert recall_at_k(retrieved, relevant, k=4) == pytest.approx(2 / 3)
    assert hit_rate_at_k(retrieved, relevant, k=4) == pytest.approx(1.0)
    assert reciprocal_rank(retrieved, relevant, k=4) == pytest.approx(0.5)

    expected_dcg = (1 / math.log2(3)) + (1 / math.log2(5))
    expected_idcg = (1 / math.log2(2)) + (1 / math.log2(3)) + (1 / math.log2(4))
    assert ndcg_at_k(retrieved, relevant, k=4) == pytest.approx(expected_dcg / expected_idcg)

    assert precision_at_k(["c1", "c1"], ["c1"], k=4) == pytest.approx(0.25)
    assert recall_at_k(["c1"], [], k=4) == 0.0
    with pytest.raises(ValueError):
        precision_at_k(["c1"], ["c1"], k=0)


def test_dataset_60_items_match_real_pdf_chunks(local_index):
    dataset = load_dataset()

    assert len(dataset) == 60
    assert sum(len(local_index[d][0]) for d in local_index) == 72

    all_chunk_ids = {c["chunk_id"] for dept in local_index for c in local_index[dept][0]}
    counts: dict[str, int] = {}
    for row in dataset:
        counts[row["department"]] = counts.get(row["department"], 0) + 1
        assert row["reference"].strip()
        assert row["relevant_chunk_ids"]
        for cid in row["relevant_chunk_ids"]:
            assert cid in all_chunk_ids

    assert counts == {"finance": 15, "hr": 15, "it": 15, "legal": 15}


def test_real_pdf_fastembed_retrieval_all_60_queries(local_index):
    dataset = load_dataset()
    summary, _ = run_retrieval(dataset, local_index, k=4)

    assert summary["overall"]["count"] == 60
    assert summary["overall"]["hit_rate_at_4"] >= 0.85
    assert summary["embedding_separation"]["mean_margin"] > 0.0


def test_fastembed_and_groq_judge_adapters():
    emb = FastEmbedEmbeddings()
    assert len(emb.embed_text("VPN troubleshooting steps")) == 384

    class Verdict(BaseModel):
        verdict: int

    mock_client = MagicMock()
    mock_client._chat_text.return_value = '<think>check</think>\n{"verdict": 1}'
    mock_client._strip_thinking_tags.return_value = '{"verdict": 1}'

    llm = GroqJudgeLLM(client=mock_client)
    assert llm.generate("prompt", Verdict).verdict == 1


def test_score_sample_with_ragas_mocked():
    metric = MagicMock()

    async def fake_ascore(**_kwargs):
        return MagicMock(value=0.9)

    metric.ascore = fake_ascore
    bundle = {k: metric for k in ("faithfulness", "answer_relevancy", "context_precision", "context_recall")}
    scores = asyncio.run(
        score_sample_with_ragas(
            {"question": "q", "answer": "a", "contexts": ["c"], "reference": "r"},
            bundle,
        )
    )
    assert all(v == pytest.approx(0.9) for v in scores.values())
