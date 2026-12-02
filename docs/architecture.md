# System Architecture — Multi-Department Agentic RAG

![System Architecture](./images/architecture.png)

## Layer Breakdown

| Layer | Technology | Responsibility |
|---|---|---|
| **Frontend** | React 19, Vite, TypeScript, Tailwind CSS v4 | 3-tab workspace: Employee Chat (live SSE Agent Trace), Admin KB Manager, Support Tickets |
| **API Server** | FastAPI, Uvicorn, Pydantic v2 | REST & SSE endpoints (`/api/admin`, `/api/chat`, `/api/tickets`, `/health`), CORS for `localhost:5173` |
| **Orchestrator** | LangGraph `StateGraph` + `MemorySaver` | Turn reset, clarification merge, routing, batch grading, max-2 rewrites, IT-only fallback |
| **LLM Split** | Groq Free Tier (3 independent buckets) | `openai/gpt-oss-20b` (router), `qwen/qwen3.8-27b` (grader), `openai/gpt-oss-120b` (answer) |
| **Fallback LLM** | Google Gemini (`gemini-2.5-flash`) | Optional fallback when `GEMINI_API_KEY` is set and Groq fails after retries |
| **Embeddings** | `fastembed` (`BAAI/bge-small-en-v1.5`) | 384-dimensional local ONNX embeddings (CPU, no PyTorch) |
| **Vector DB** | Pinecone Serverless (`enterprise-support-kb`) | 384-dim `cosine` index with 4 isolated namespaces: `it`, `hr`, `finance`, `legal` |
| **Relational DB** | SQLite (`backend/app.db`, SQLAlchemy) | Stores `document`, `ticket`, and `feedback` records |
| **Web Search** | Tavily Search API (`max_results=3`) | Strictly restricted to `it` fallback; blocked for `hr`, `finance`, and `legal` |

## Rate-Limit Resilience (Groq Free Tier)

- Each model runs in its own **8,000 TPM / 30 RPM / 1,000 RPD** bucket.
- Router and grader calls use `reasoning_effort="low"` and `max_tokens=400`, stripping `<think>...</think>` tags before JSON parsing.
- Transient `429` / `RateLimitError` responses retry with backoff (`2s -> 5s -> 10s`).
