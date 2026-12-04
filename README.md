# Multi-Department Agentic Support Assistant

A full-stack **Multi-Department Agentic RAG** application built with **Langgraph, Pinecone, Groq, OpenAI, Fastembed, Tavily, FastAPI, React, and Tailwind CSS**. Employees ask questions in a live-streaming chat workspace, admins manage department-isolated PDF knowledge bases behind an admin login gate, and unresolved requests escalate to a real-time support ticket dashboard.

![System Architecture](./docs/images/architecture.png)

## Key Features

- **Department-Isolated RAG**: Separate Pinecone Serverless namespaces (`it`, `hr`, `finance`, `legal`) with local 384-dimensional ONNX embeddings (`fastembed`, no PyTorch required).
- **Clarification & Turn Reset**: Ambiguous queries pause for a single follow-up question via LangGraph's checkpointer and merge cleanly on the next turn.
- **Single-Batch Relevance Grading**: Grades all retrieved chunks in one LLM call, rewriting the query up to 2 times if insufficient.
- **Strict Department Guardrail**: Tavily web search is restricted exclusively to `it` fallback; unresolved `hr`, `finance`, and `legal` queries (or unresolved `it` queries) automatically open a SQLite support ticket (`TKT-{DEPT}-XXXX`).
- **Rate-Limit-Safe 3-Model Groq Split**: Distributes router, grader, and answer generation across three independent Groq Free Tier model buckets with backoff retries and optional Gemini fallback.
- **Admin Gate & Real-Time Operations**: Admin-only sign-in unlocks Knowledge Base stats and PDF ingestion; Support Tickets tracks real-time `Created` / `Resolved` timestamps, resolution notes, and filters.

> [!IMPORTANT]
> **Department Guardrail:** External web search (Tavily) is never executed for `hr`, `finance`, or `legal` queries. Unresolved questions in those departments always escalate directly to an internal SQLite support ticket.

## Application Preview

### Employee Support Chat (Live SSE Agent Trace & Clean Markdown Answers)

![Employee Chat Page](./docs/output/chat_page.png)

### Admin Sign-In & Knowledge Base Manager

| Admin Sign-In Gate | Knowledge Base Stats & PDF Ingestion |
|---|---|
| ![Admin Login](./docs/output/admin_login_page.png) | ![Admin Dashboard](./docs/output/admin_page.png) |

### Support Tickets & Full Resolution History

![Support Tickets Dashboard](./docs/output/ticket_page.png)

## Architecture & Workflow Diagrams

Detailed technical docs live in [`docs/`](./docs):

- [System Architecture](./docs/architecture.md)
- [LangGraph Workflow](./docs/graph.md)
- [SQLite & Pinecone Schema](./docs/database.md)
- [FastAPI & SSE API Reference](./docs/api.md)

| LangGraph Workflow | Database & Vector Store | API & SSE Flow |
|---|---|---|
| ![Workflow](./docs/images/workflow.png) | ![Database](./docs/images/database.png) | ![API Flow](./docs/images/api.png) |

### 3-Model Groq Free-Tier Split

| Role | Model | Responsibility |
|---|---|---|
| `GROQ_ROUTER_MODEL` | `openai/gpt-oss-20b` | `assess_and_route`, `rewrite_query`, ticket summary |
| `GROQ_GRADER_MODEL` | `qwen/qwen3.8-27b` | `batch_grade_docs`, `grade_web_results` |
| `GROQ_SMART_MODEL` | `openai/gpt-oss-120b` | `generate_answer` |

## Prerequisites

- **Python 3.12+** with [`uv`](https://docs.astral.sh/uv/)
- **Node.js 20+** with `npm`
- Free-tier API keys for **Groq**, **Pinecone** (`384` dims, `cosine` metric), and **Tavily** (plus optional **Google Gemini** fallback)

## Quick Start (Windows PowerShell)

### 1. Configure Environment Variables

Copy `.env.example` to `.env` in the repository root and set your keys:

```powershell
Copy-Item .env.example .env
```

> [!NOTE]
> `.env` is loaded automatically from the repository root by `backend/app/config.py`. Default local admin credentials in `.env.example` are `ADMIN_USERNAME=admin` and `ADMIN_PASSWORD=admin123`.

### 2. Start the Backend (FastAPI)

```powershell
cd backend
uv sync
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

API server runs at `http://127.0.0.1:8000` (`GET /health` returns `{"status": "ok"}`).

### 3. Start the Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173/` in your browser to access **Employee Chat**, **Knowledge Base**, and **Support Tickets**.

## API Reference

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service health check |
| `POST` | `/api/auth/login` | Verify admin ID and password |
| `GET` | `/api/admin/stats` | Real-time Knowledge Base document & chunk stats |
| `POST` | `/api/admin/upload` | Ingest a department PDF (purges prior chunks of the same filename) |
| `GET` | `/api/admin/docs` | List indexed documents |
| `DELETE` | `/api/admin/docs/{doc_id}` | Delete vectors by prefix and remove SQLite record |
| `POST` | `/api/chat/stream` | Run LangGraph workflow and stream SSE `step` / `done` events |
| `POST` | `/api/chat/feedback` | Record `"up"` / `"down"` rating and optional comment |
| `GET` | `/api/tickets` | List tickets (optional `department` and `status` filters) |
| `POST` | `/api/tickets/{ticket_id}/resolve` | Mark a ticket `CLOSED` with real UTC `resolved_at` and optional note |

## Testing & Verification

### Backend Tests

```powershell
cd backend
uv run pytest -v
```

Runs **44 offline unit and API tests** covering configuration, SQLite models/CRUD, PDF ingestion, Groq client retry/tag stripping, LangGraph routing/guardrails, admin auth/stats, and FastAPI endpoints (external Groq, Pinecone, and Tavily calls are mocked).

### Frontend Lint & Build

```powershell
cd frontend
npm run lint
npm run build
```

## Evaluation Framework & Benchmark Results

A clean, lightweight RAG evaluation suite lives in [`evaluation/`](./evaluation/README.md), grounded in the 4 department PDFs in [`test/`](./test) (**72 chunks** across **26 pages**) with **60 human-verified QA pairs** (`15` per department in [`evaluation/dataset.jsonl`](./evaluation/dataset.jsonl)) and **Ragas (`v0.4.4`)**.

### Run Evaluation Suite (PowerShell)

```powershell
cd backend
$env:PYTHONPATH = "..\;."
uv run pytest ..\evaluation\test_evaluation.py -v
uv run python ..\evaluation\evaluate_rag.py --retrieval-only
uv run python ..\evaluation\evaluate_rag.py
```

Generates [`evaluation/results.json`](./evaluation/results.json).

### Verified Numerical Summary

> [!NOTE]
> Retrieval (`K=4`) ran locally with `fastembed` (`BAAI/bge-small-en-v1.5`, 384-dim cosine) over all **60** QA pairs. End-to-end **Ragas (`v0.4.4`)** scoring ran live against Groq Free Tier (`openai/gpt-oss-120b` / `openai/gpt-oss-20b` + `qwen/qwen3.8-27b`) and local `fastembed`, completing **54 / 60** items (`15` Finance, `15` HR, `15` IT, `9` Legal) before all three Groq Free Tier `200,000` TPD buckets reached daily token exhaustion.

#### 1. Automated Test & Build Coverage

| Suite | Scope | Result |
|---|---|---|
| `backend/tests/` (`uv run pytest -v`) | Unit, DB/CRUD, ingestion, LangGraph, FastAPI | **44 / 44 passed** |
| `evaluation/test_evaluation.py` | Retrieval math, 60-item dataset integrity, `fastembed` `K=4`, Ragas adapter | **5 / 5 passed** |
| `frontend` (`npm run lint` + `npm run build`) | `oxlint` (`14` files) + `tsc -b && vite build` | **0 warnings / 0 errors** |

#### 2. Real-PDF Retrieval Metrics (`K = 4`, 60 human-verified queries: 15 per department)

| Metric | Overall (`60`) | `Finance` (`15`) | `HR` (`15`) | `IT` (`15`) | `Legal` (`15`) |
|---|---|---|---|---|---|
| **Precision@4** | **0.4250** | `0.4667` | `0.4333` | `0.4167` | `0.3833` |
| **Recall@4** | **0.8556** | `0.9222` | `0.9111` | `0.7556` | `0.8333` |
| **Hit Rate@4** | **0.9833** | `1.0000` | `1.0000` | `0.9333` | `1.0000` |
| **MRR** | **0.9333** | `0.9667` | `0.9333` | `0.9000` | `0.9333` |
| **nDCG@4** | **0.8421** | `0.9096` | `0.8740` | `0.7609` | `0.8238` |

- **Top-K Sensitivity (`60` queries):** `K=1` (`Precision@1 = 0.8833`, `Recall@1 = 0.5250`, `Hit Rate@1 = 0.8833`, `MRR = 0.8833`) → `K=2` (`Precision@2 = 0.6500`, `Recall@2 = 0.7083`, `Hit Rate@2 = 0.9833`, `MRR = 0.9333`) → `K=4` (`Precision@4 = 0.4250`, `Recall@4 = 0.8556`, `Hit Rate@4 = 0.9833`, `nDCG@4 = 0.8421`).
- **Embedding Cosine Separation (`BAAI/bge-small-en-v1.5`):** Relevant mean `0.7259` vs. non-relevant mean `0.6212` (**`+0.1047` margin**).

#### 3. Ragas (`v0.4.4`) Live RAG Evaluation (`54` scored QA pairs across 4 PDFs)

| Metric | Overall (`54`) | `Finance` (`15`) | `HR` (`15`) | `IT` (`15`) | `Legal` (`9`) |
|---|---|---|---|---|---|
| **Faithfulness (Ragas)** | **0.9365** | `0.9433` | `0.9635` | `0.8867` | `0.9630` |
| **Answer Relevancy (Ragas)** | **0.9135** | `0.9062` | `0.9090` | `0.9367` | `0.8944` |
| **Context Precision (Ragas)** | **0.8951** | `0.9444` | `0.9148` | `0.8463` | `0.8611` |
| **Context Recall (Ragas)** | **0.9722** | `1.0000` | `1.0000` | `0.9333` | `0.9444` |

> [!TIP]
> Re-uploading a PDF with the same filename in **Knowledge Base** automatically removes its prior `{sanitized_filename}#` vectors from Pinecone before upserting the updated chunks.
