# RAG Evaluation (`evaluation/`)

A lightweight, reproducible evaluation suite for the **Multi-Department Agentic Support Assistant**, built directly on the 4 department PDFs in [`../test/`](../test).

## What We Built

1. **Human-Verified Dataset (`dataset.jsonl`):** Created **60 QA pairs** (`15` Finance, `15` HR, `15` IT, `15` Legal) directly from the 4 PDFs (**26 pages**, **72 chunks**). Every question, reference answer, page citation, and ground-truth chunk ID is verified against the actual PDF text.
2. **Local Vector Retrieval (`K = 4`):** Uses the production chunking (`1200` chars, `150` overlap) and `fastembed` (`BAAI/bge-small-en-v1.5`, 384-dim cosine) to retrieve the top 4 chunks per department namespace.
3. **End-to-End Ragas (`v0.4.4`) Scoring:** Generates grounded answers with Groq and evaluates them using `Faithfulness`, `AnswerRelevancy`, `ContextPrecision`, and `ContextRecall`, with incremental caching in `.ragas_cache.jsonl`.

## Evaluation Pipeline

```text
test/*.pdf (4 PDFs, 72 chunks)
        │
        ▼  extract_pages() + chunk_text(1200, 150) + fastembed (384-dim)
Department Vector Index (finance | hr | it | legal)
        │
        ▼  dataset.jsonl (60 QA pairs) ──► top_k=4 cosine retrieval
Retrieval Metrics (Precision@4, Recall@4, Hit Rate@4, MRR, nDCG@4)
        │
        ▼  Groq answer generation + Ragas 0.4.4
Generation Metrics (Faithfulness, Answer Relevancy, Context Precision, Context Recall)
        │
        ▼
results.json
```

## Files

| File | Purpose |
|---|---|
| `dataset.jsonl` | 60 verified QA pairs (`15` per department) |
| `metrics.py` | Retrieval metrics (`K=4`) and Ragas `v0.4.4` wrappers |
| `evaluate_rag.py` | End-to-end CLI runner writing `results.json` |
| `test_evaluation.py` | Offline pytest suite (metric math, dataset integrity, `K=4` retrieval, mocked Ragas) |
| `results.json` | Latest measured evaluation results |

## Results

### Retrieval (`K = 4`, `60 / 60` queries)

| Metric | Overall (`60`) | `Finance` (`15`) | `HR` (`15`) | `IT` (`15`) | `Legal` (`15`) |
|---|---|---|---|---|---|
| **Precision@4** | `0.4250` | `0.4667` | `0.4333` | `0.4167` | `0.3833` |
| **Recall@4** | `0.8556` | `0.9222` | `0.9111` | `0.7556` | `0.8333` |
| **Hit Rate@4** | `0.9833` | `1.0000` | `1.0000` | `0.9333` | `1.0000` |
| **MRR** | `0.9333` | `0.9667` | `0.9333` | `0.9000` | `0.9333` |
| **nDCG@4** | `0.8421` | `0.9096` | `0.8740` | `0.7609` | `0.8238` |

> [!NOTE]
> Relevant chunks averaged `0.7259` cosine similarity vs. `0.6212` for non-relevant chunks (`+0.1047` margin).

### Ragas (`v0.4.4`, `54 / 60` scored)

| Metric | Overall (`54`) | `Finance` (`15`) | `HR` (`15`) | `IT` (`15`) | `Legal` (`9`) |
|---|---|---|---|---|---|
| **Faithfulness** | `0.9365` | `0.9433` | `0.9635` | `0.8867` | `0.9630` |
| **Answer Relevancy** | `0.9135` | `0.9062` | `0.9090` | `0.9367` | `0.8944` |
| **Context Precision** | `0.8951` | `0.9444` | `0.9148` | `0.8463` | `0.8611` |
| **Context Recall** | `0.9722` | `1.0000` | `1.0000` | `0.9333` | `0.9444` |

> [!NOTE]
> Live Ragas scoring completed 54 of 60 items before Groq Free Tier's `200,000` tokens-per-day (TPD) limit was reached on `leg-10`. Completed items are cached in `.ragas_cache.jsonl`.

## How to Run (PowerShell)

```powershell
cd f:\project\backend
$env:PYTHONPATH = "..\;."

# Offline tests (0 API calls)
uv run pytest ..\evaluation\test_evaluation.py -v

# Retrieval-only evaluation on all 60 questions
uv run python ..\evaluation\evaluate_rag.py --retrieval-only

# Full evaluation (retrieval + live Groq + Ragas)
uv run python ..\evaluation\evaluate_rag.py
```
