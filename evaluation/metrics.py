"""Clean retrieval (K=4) and Ragas (v0.4.4) evaluation metrics."""

from __future__ import annotations

import asyncio
import json
import math
import time
from typing import Any, Iterable, Sequence, Type

import numpy as np
from ragas.embeddings import BaseRagasEmbedding
from ragas.llms import InstructorBaseRagasLLM
from ragas.metrics.collections import (
    AnswerRelevancy,
    ContextPrecision,
    ContextRecall,
    Faithfulness,
)

from app.services.llm_client import GRADER_MODEL, ROUTER_MODEL, SMART_MODEL, GroqClient
from app.services.vector_store import embed_texts


def _dedupe(items: Sequence[str]) -> list[str]:
    return list(dict.fromkeys(items))


def precision_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int = 4) -> float:
    if k <= 0:
        raise ValueError(f"k must be positive, got {k}")
    rel = set(relevant)
    hits = sum(1 for doc_id in _dedupe(retrieved)[:k] if doc_id in rel)
    return hits / float(k)


def recall_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int = 4) -> float:
    if k <= 0:
        raise ValueError(f"k must be positive, got {k}")
    rel = set(relevant)
    if not rel:
        return 0.0
    hits = sum(1 for doc_id in _dedupe(retrieved)[:k] if doc_id in rel)
    return hits / float(len(rel))


def hit_rate_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int = 4) -> float:
    if k <= 0:
        raise ValueError(f"k must be positive, got {k}")
    rel = set(relevant)
    return 1.0 if any(doc_id in rel for doc_id in _dedupe(retrieved)[:k]) else 0.0


def reciprocal_rank(retrieved: Sequence[str], relevant: Iterable[str], k: int = 4) -> float:
    if k <= 0:
        raise ValueError(f"k must be positive, got {k}")
    rel = set(relevant)
    for rank, doc_id in enumerate(_dedupe(retrieved)[:k], start=1):
        if doc_id in rel:
            return 1.0 / float(rank)
    return 0.0


def ndcg_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int = 4) -> float:
    if k <= 0:
        raise ValueError(f"k must be positive, got {k}")
    rel = set(relevant)
    if not rel:
        return 0.0
    top = _dedupe(retrieved)[:k]
    dcg = sum(1.0 / math.log2(rank + 1) for rank, doc_id in enumerate(top, start=1) if doc_id in rel)
    ideal_hits = min(k, len(rel))
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0 else 0.0


def _avg_for_k(records: Sequence[dict], k: int) -> dict:
    n = len(records)
    if n == 0:
        return {"count": 0}
    return {
        "count": n,
        f"precision_at_{k}": round(float(np.mean([precision_at_k(r["retrieved_ids"], r["relevant_chunk_ids"], k) for r in records])), 4),
        f"recall_at_{k}": round(float(np.mean([recall_at_k(r["retrieved_ids"], r["relevant_chunk_ids"], k) for r in records])), 4),
        f"hit_rate_at_{k}": round(float(np.mean([hit_rate_at_k(r["retrieved_ids"], r["relevant_chunk_ids"], k) for r in records])), 4),
        "mrr": round(float(np.mean([reciprocal_rank(r["retrieved_ids"], r["relevant_chunk_ids"], k) for r in records])), 4),
        f"ndcg_at_{k}": round(float(np.mean([ndcg_at_k(r["retrieved_ids"], r["relevant_chunk_ids"], k) for r in records])), 4),
    }


def score_retrieval(records: Sequence[dict], k: int = 4) -> dict:
    """Compute overall, K=(1,2,4), and per-department IR retrieval metrics."""
    evaluable = [r for r in records if r.get("relevant_chunk_ids")]
    by_dept = {
        dept: _avg_for_k([r for r in evaluable if r["department"] == dept], k)
        for dept in sorted({r["department"] for r in evaluable})
    }
    return {
        "overall": _avg_for_k(evaluable, k),
        "top_k": {f"k={kv}": _avg_for_k(evaluable, kv) for kv in (1, 2, 4)},
        "by_department": by_dept,
    }


class FastEmbedEmbeddings(BaseRagasEmbedding):
    """Local fastembed ONNX embeddings (BAAI/bge-small-en-v1.5, 384-dim) for Ragas."""

    def embed_text(self, text: str, **kwargs: Any) -> list[float]:
        return embed_texts([text])[0]

    async def aembed_text(self, text: str, **kwargs: Any) -> list[float]:
        return await asyncio.to_thread(self.embed_text, text)


class GroqJudgeLLM(InstructorBaseRagasLLM):
    """Rate-limit-safe Groq LLM adapter for Ragas structured outputs."""

    def __init__(self, client: GroqClient | None = None):
        self.client = client or GroqClient()
        # Use router/grader buckets for judging so SMART_MODEL stays reserved for generation
        self.models = [ROUTER_MODEL, GRADER_MODEL]
        self._idx = 0

    def _next_models(self) -> list[str]:
        start = self._idx % len(self.models)
        self._idx += 1
        return self.models[start:] + self.models[:start]

    def generate(self, prompt: str, response_model: Type[Any]) -> Any:
        schema = json.dumps(response_model.model_json_schema())
        system_prompt = (
            "You are a precise RAG evaluator. Keep reason fields under 15 words. "
            f"Return ONLY valid JSON matching this schema:\n{schema}"
        )
        last_err: Exception | None = None
        for model in self._next_models():
            try:
                raw = self.client._chat_text(
                    model=model,
                    system_prompt=system_prompt,
                    user_prompt=prompt,
                    max_tokens=2000,
                    use_reasoning_effort=True,
                    response_format={"type": "json_object"},
                )
            except Exception as exc:
                if "response_format" in str(exc).lower():
                    try:
                        raw = self.client._chat_text(
                            model=model,
                            system_prompt=system_prompt,
                            user_prompt=prompt,
                            max_tokens=2000,
                            use_reasoning_effort=True,
                        )
                    except Exception as inner:
                        last_err = inner
                        time.sleep(1.0)
                        continue
                else:
                    last_err = exc
                    time.sleep(1.0)
                    continue

            cleaned = self.client._strip_thinking_tags(raw)
            try:
                return response_model.model_validate_json(cleaned)
            except Exception as parse_err:
                s, e = cleaned.find("{"), cleaned.rfind("}") + 1
                if s >= 0 and e > s:
                    try:
                        return response_model.model_validate_json(cleaned[s:e])
                    except Exception as sub_err:
                        last_err = sub_err
                else:
                    last_err = parse_err
        raise RuntimeError(f"GroqJudgeLLM failed across models: {last_err}") from last_err

    async def agenerate(self, prompt: str, response_model: Type[Any]) -> Any:
        return await asyncio.to_thread(self.generate, prompt, response_model)


async def score_sample_with_ragas(
    sample: dict,
    metrics_bundle: dict[str, Any],
) -> dict:
    """Score one sample across Faithfulness, AnswerRelevancy, ContextPrecision, ContextRecall."""
    f = await metrics_bundle["faithfulness"].ascore(
        user_input=sample["question"],
        response=sample["answer"],
        retrieved_contexts=sample["contexts"],
    )
    ar = await metrics_bundle["answer_relevancy"].ascore(
        user_input=sample["question"],
        response=sample["answer"],
    )
    cp = await metrics_bundle["context_precision"].ascore(
        user_input=sample["question"],
        reference=sample["reference"],
        retrieved_contexts=sample["contexts"],
    )
    cr = await metrics_bundle["context_recall"].ascore(
        user_input=sample["question"],
        retrieved_contexts=sample["contexts"],
        reference=sample["reference"],
    )
    return {
        "faithfulness": round(float(f.value), 4) if f.value is not None else None,
        "answer_relevancy": round(float(ar.value), 4) if ar.value is not None else None,
        "context_precision": round(float(cp.value), 4) if cp.value is not None else None,
        "context_recall": round(float(cr.value), 4) if cr.value is not None else None,
    }


def build_ragas_metrics(
    llm: InstructorBaseRagasLLM | None = None,
    embeddings: BaseRagasEmbedding | None = None,
) -> dict[str, Any]:
    eval_llm = llm or GroqJudgeLLM()
    eval_emb = embeddings or FastEmbedEmbeddings()
    return {
        "faithfulness": Faithfulness(llm=eval_llm),
        "answer_relevancy": AnswerRelevancy(llm=eval_llm, embeddings=eval_emb, strictness=1),
        "context_precision": ContextPrecision(llm=eval_llm),
        "context_recall": ContextRecall(llm=eval_llm),
    }
