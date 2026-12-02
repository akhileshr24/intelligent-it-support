# Multi-Department Agentic Support Assistant

A full-stack **Multi-Department Agentic RAG** application built with **100% free-tier resources**. Employees ask questions in a live-streaming chat workspace, admins manage department-isolated PDF knowledge bases behind an admin login gate, and unresolved requests escalate to a real-time support ticket dashboard.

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

> [!TIP]
> Re-uploading a PDF with the same filename in **Knowledge Base** automatically removes its prior `{sanitized_filename}#` vectors from Pinecone before upserting the updated chunks.
