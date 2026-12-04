"""Run K=4 fastembed retrieval and Ragas evaluation on f:\\project\\test\\*.pdf."""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from app.services.ingestion import chunk_text, extract_pages, sanitize_filename
from app.services.llm_client import ROUTER_MODEL, SMART_MODEL, GroqClient
from app.services.vector_store import embed_texts
from evaluation.metrics import build_ragas_metrics, score_retrieval, score_sample_with_ragas

EVAL_DIR = Path(__file__).resolve().parent
TEST_PDF_DIR = EVAL_DIR.parent / "test"
DATASET_PATH = EVAL_DIR / "dataset.jsonl"
RESULTS_PATH = EVAL_DIR / "results.json"
CACHE_PATH = EVAL_DIR / ".ragas_cache.jsonl"

DEPT_PDFS = {
    "finance": "Company_Finance_KB.pdf",
    "hr": "Company_HR_KB.pdf",
    "it": "Company_IT_KB.pdf",
    "legal": "Company_Legal_KB.pdf",
}


def load_dataset(path: Path = DATASET_PATH) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def build_local_index(pdf_dir: Path = TEST_PDF_DIR) -> dict[str, tuple[list[dict], np.ndarray]]:
    """Extract, chunk, and embed all 4 department PDFs using production helpers."""
    index: dict[str, tuple[list[dict], np.ndarray]] = {}
    for dept, filename in DEPT_PDFS.items():
        pages = extract_pages((pdf_dir / filename).read_bytes())
        prefix = sanitize_filename(filename)
        chunks: list[dict] = []
        idx = 0
        for page_num, text in pages:
            for piece in chunk_text(text):
                idx += 1
                chunks.append(
                    {
                        "chunk_id": f"{prefix}#p{page_num}_c{idx}",
                        "source_file": filename,
                        "page_number": page_num,
                        "department": dept,
                        "text": piece,
                    }
                )
        vecs = np.asarray(embed_texts([c["text"] for c in chunks]), dtype=np.float64)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        index[dept] = (chunks, vecs / np.where(norms == 0.0, 1.0, norms))
    return index


def retrieve_top_k(
    index: dict[str, tuple[list[dict], np.ndarray]],
    question: str,
    department: str,
    top_k: int = 4,
) -> tuple[list[dict], dict]:
    """Return top_k chunks in a single department namespace plus positive/negative cosine stats."""
    chunks, mat = index[department]
    q = np.asarray(embed_texts([question])[0], dtype=np.float64)
    q = q / (float(np.linalg.norm(q)) or 1.0)
    scores = mat @ q
    order = np.argsort(scores)[::-1]
    top = [{**chunks[int(i)], "score": float(scores[int(i)])} for i in order[:top_k]]
    return top, {"scores": scores, "chunks": chunks}


def run_retrieval(dataset: list[dict], index: dict, k: int = 4) -> tuple[dict, list[dict]]:
    records: list[dict] = []
    pos_scores: list[float] = []
    neg_scores: list[float] = []

    for row in dataset:
        top_docs, raw = retrieve_top_k(index, row["question"], row["department"], top_k=k)
        rel_set = set(row["relevant_chunk_ids"])
        for chunk, score in zip(raw["chunks"], raw["scores"]):
            (pos_scores if chunk["chunk_id"] in rel_set else neg_scores).append(float(score))

        records.append(
            {
                "id": row["id"],
                "department": row["department"],
                "question": row["question"],
                "reference": row["reference"],
                "relevant_chunk_ids": row["relevant_chunk_ids"],
                "retrieved_ids": [d["chunk_id"] for d in top_docs],
                "top_docs": top_docs,
            }
        )

    summary = score_retrieval(records, k=k)
    summary["embedding_separation"] = {
        "mean_relevant_cosine": round(float(np.mean(pos_scores)), 4),
        "mean_non_relevant_cosine": round(float(np.mean(neg_scores)), 4),
        "mean_margin": round(float(np.mean(pos_scores) - np.mean(neg_scores)), 4),
    }
    return summary, records


def _aggregate_ragas(items: list[dict]) -> dict:
    keys = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")

    def _means(subset: list[dict]) -> dict:
        out: dict[str, float | int | None] = {"count": len(subset)}
        for m in keys:
            vals = [x["ragas"][m] for x in subset if x["ragas"].get(m) is not None]
            out[m] = round(float(np.mean(vals)), 4) if vals else None
        return out

    return {
        "overall": _means(items),
        "by_department": {
            dept: _means([x for x in items if x["department"] == dept])
            for dept in sorted({x["department"] for x in items})
        },
    }


def run_ragas(records: list[dict], limit: int | None = None) -> tuple[dict, list[dict]]:
    subset = records[:limit] if limit else records
    cached: dict[str, dict] = {}
    if CACHE_PATH.exists():
        for line in CACHE_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                cached[item["id"]] = item

    groq_client = GroqClient()
    from app.config import settings

    if settings.gemini_api_key.startswith("your_"):
        groq_client.use_gemini = False
    metrics_bundle = build_ragas_metrics(llm=None)
    metrics_bundle["faithfulness"].llm.client.use_gemini = groq_client.use_gemini

    async def _evaluate_all() -> list[dict]:
        results: list[dict] = []
        for idx, rec in enumerate(subset, start=1):
            if rec["id"] in cached:
                results.append(cached[rec["id"]])
                print(f"[{idx}/{len(subset)}] {rec['id']} (cached)", flush=True)
                continue

            ctx_str = "\n\n".join(
                f"[Source: {d['source_file']} (Page {d['page_number']})]\n{d['text']}"
                for d in rec["top_docs"]
            )
            try:
                generator_model = SMART_MODEL
                try:
                    answer = groq_client.generate_answer(context=ctx_str, question=rec["question"])
                except Exception as gen_exc:
                    if "429" not in str(gen_exc) and "rate_limit" not in str(gen_exc).lower():
                        raise
                    generator_model = ROUTER_MODEL
                    answer = groq_client._chat_text(
                        ROUTER_MODEL,
                        (
                            "You are a helpful assistant for the Multi-Department Agentic RAG app.\n"
                            "Write a concise answer strictly grounded in the provided context.\n"
                            "Always include inline citations (Source: <filename>.pdf (Page <N>) or web URL).\n"
                            "Never hallucinate. If the answer is not in the context, say so."
                        ),
                        f"Context:\n{ctx_str}\n\nQuestion: {rec['question']}",
                        max_tokens=800,
                        use_reasoning_effort=True,
                    )
                sample = {
                    "question": rec["question"],
                    "answer": answer,
                    "contexts": [d["text"] for d in rec["top_docs"]],
                    "reference": rec["reference"],
                }
                ragas_scores = await score_sample_with_ragas(sample, metrics_bundle)
            except Exception as exc:
                print(f"[{idx}/{len(subset)}] {rec['id']} FAILED ({exc}); stopping Ragas loop gracefully.", flush=True)
                break
            entry = {
                "id": rec["id"],
                "department": rec["department"],
                "generator_model": generator_model,
                "question": rec["question"],
                "retrieved_chunk_ids": rec["retrieved_ids"],
                "relevant_chunk_ids": rec["relevant_chunk_ids"],
                "answer": answer,
                "reference": rec["reference"],
                "ragas": ragas_scores,
            }
            with CACHE_PATH.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry) + "\n")
            results.append(entry)
            print(f"[{idx}/{len(subset)}] {rec['id']} -> {ragas_scores}", flush=True)
            time.sleep(0.5)
        return results

    evaluated = asyncio.run(_evaluate_all())
    if CACHE_PATH.exists() and len(evaluated) == len(subset):
        CACHE_PATH.unlink()
    return _aggregate_ragas(evaluated), evaluated


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate RAG pipeline on test/*.pdf with Ragas.")
    parser.add_argument("--retrieval-only", action="store_true", help="Skip live Groq + Ragas calls")
    parser.add_argument("--limit", type=int, default=None, help="Limit Ragas scoring to first N items")
    args = parser.parse_args()

    dataset = load_dataset()
    index = build_local_index()
    retrieval_summary, records = run_retrieval(dataset, index, k=4)

    ragas_summary = None
    ragas_cases = []
    if not args.retrieval_only:
        ragas_summary, ragas_cases = run_ragas(records, limit=args.limit)

    output = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "corpus": {dept: len(index[dept][0]) for dept in sorted(index)},
        "dataset_size": len(dataset),
        "retrieval": retrieval_summary,
        "ragas": ragas_summary,
        "cases": ragas_cases
        or [
            {
                "id": r["id"],
                "department": r["department"],
                "retrieved_chunk_ids": r["retrieved_ids"],
                "relevant_chunk_ids": r["relevant_chunk_ids"],
            }
            for r in records
        ],
    }
    RESULTS_PATH.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps({"retrieval": retrieval_summary["overall"], "ragas": ragas_summary}, indent=2))


if __name__ == "__main__":
    main()
