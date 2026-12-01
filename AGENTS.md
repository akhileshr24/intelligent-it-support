# AGENTS.md — Multi-Department Agentic Support Assistant

## 1. Project Goal
Build a clean, working, resume-ready **Multi-Department Agentic RAG** web app using **100% free-tier resources**. Keep the code simple, readable, and easy to explain in interviews—do NOT over-engineer for heavy enterprise production (no Docker, Redis, Celery, microservices, or complex OAuth).

- **Admin Flow:** Upload department PDFs (`it`, `hr`, `finance`, `legal`) in the React UI -> delete older chunks of that same filename from Pinecone -> extract text page-by-page -> chunk & embed locally -> store in isolated Pinecone namespaces.
- **Employee Flow:** Ask a question in the React Chat UI -> LangGraph agent checks if the question is clear, routes to the right department namespace, retrieves chunks, grades relevance in one batch call, rewrites the query up to 2 times if needed, applies strict fallback rules (Tavily web search **ONLY** for `it`; automatic SQLite support ticket for `hr`, `finance`, `legal`, or unresolved `it`), and streams live agent steps to the UI.

---

## 2. 100% Free Tech Stack & Environment
- **OS & Python:** Windows (PowerShell-compatible commands only). Use `uv` with Python 3.12+.
- **Backend:** FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`, LangGraph, SQLite (SQLAlchemy + LangGraph SQLite checkpointer).
- **Frontend:** React (Vite + TypeScript) + Tailwind CSS.
- **LLM Provider:** **Groq Free Tier ONLY** (with optional Google Gemini Free API fallback via `google-genai` if `GEMINI_API_KEY` is set).
- **Vector DB:** Pinecone Free Starter (Serverless, 1 index, `384` dimensions, `cosine` metric, 4 namespaces: `it`, `hr`, `finance`, `legal`).
- **Embeddings:** `fastembed` (`BAAI/bge-small-en-v1.5`, 384 dimensions) — lightweight ONNX model for 8 GB RAM laptops. Do NOT install PyTorch or `sentence-transformers`.
- **Web Search:** Tavily Free API (restricted strictly to `it` fallback).

---

## 3. Exact LangGraph Workflow
1. **Turn Reset & Clarification Merge:**
   - On every new user turn, reset `retry_count = 0`, `retrieved_docs = []`, `web_results = []`, `citations = []`, and `ticket_id = None`.
   - If the previous turn on the same `thread_id` ended with `needs_clarification = True`, merge the previous vague query with the user's follow-up reply before routing.
2. **`assess_and_route` (`GROQ_ROUTER_MODEL`):**
   - If the query is vague/incomplete (e.g., *"My laptop isn't working"*), set `needs_clarification = True`, ask one short follow-up question, and pause the turn (saved in SQLite checkpointer).
   - If clear, set `needs_clarification = False` and pick exactly one namespace: `it`, `hr`, `finance`, or `legal`.
3. **`retrieve_kb`:**
   - Search Pinecone **ONLY** inside the chosen department namespace (`top_k = 4`).
   - Return chunk text + metadata (`source_file`, `page_number`, `department`).
4. **`batch_grade_docs` (`GROQ_GRADER_MODEL`):**
   - Grade ALL retrieved chunks in **ONE single LLM call**, returning strict JSON: `{"relevant_indices": [0, 2], "is_sufficient": true}`.
   - NEVER call the LLM separately per chunk.
5. **Routing After Grading:**
   - `is_sufficient == True` -> go to **`generate_answer`**.
   - `is_sufficient == False` and `retry_count < 2` -> go to **`rewrite_query`** (`GROQ_ROUTER_MODEL`), increment `retry_count`, and loop back to **`retrieve_kb`**.
   - `is_sufficient == False` and `retry_count >= 2` -> go to **`fallback_router`**.
6. **`fallback_router` Guardrail (CRITICAL):**
   - If `department == "it"` -> **`web_search`** (Tavily, `max_results = 3`) -> **`grade_web_results`** (`GROQ_GRADER_MODEL`) -> if relevant, **`generate_answer`** (with URL citations); else **`create_ticket`**.
   - If `department in ["hr", "finance", "legal"]` -> **BLOCK web search** and go directly to **`create_ticket`**.
7. **`generate_answer` (`GROQ_SMART_MODEL`):**
   - Write a concise answer strictly grounded in approved chunks or approved IT web results.
   - Always include inline citations (`Source: <filename>.pdf (Page <N>)` or web URL). Never hallucinate.
8. **`create_ticket`:**
   - Summarize the issue (`GROQ_ROUTER_MODEL`), save to SQLite `tickets` table (`ticket_id` like `TKT-HR-1042`, `department`, `user_query`, `summary`, `status="OPEN"`, `created_at`), and return a polite message with the Ticket ID.

---

## 4. CRITICAL: Groq Free-Tier 3-Model Split (Rate-Limit Safe)
Each Groq Free Tier model has its own independent **8,000 TPM / 30 RPM / 1,000 RPD** bucket. Split the workload across 3 models so 2 query rewrites never cause `429` crashes:

1. **3-Model Split (24,000 Combined TPM):**
   - `GROQ_ROUTER_MODEL=openai/gpt-oss-20b` -> `assess_and_route`, `rewrite_query`, ticket summary.
   - `GROQ_GRADER_MODEL=qwen/qwen3.8-27b` -> `batch_grade_docs`, `grade_web_results`.
   - `GROQ_SMART_MODEL=openai/gpt-oss-120b` -> `generate_answer`.
2. **Reasoning-Model Rules:**
   - Pass `reasoning_effort="low"` on router and grader calls so thinking tokens stay tiny.
   - Use `max_tokens=400` for JSON grading calls so reasoning text does not cut off the JSON.
   - Strip any `<think>...</think>` tags before parsing JSON.
3. **Token Budgeting:**
   - Chunk size: `chunk_size=1200` chars, `chunk_overlap=150` chars.
   - `top_k = 4` max; truncate each chunk sent to the grader to `900` chars max.
   - Keep system prompts short and crisp.
4. **Simple Resilient Client (`backend/app/services/llm_client.py`):**
   - Simple Python retry loop with `time.sleep` backoff (`2s -> 5s -> 10s`) on HTTP `429` / `RateLimitError` (no heavy retry libraries needed).
   - If `GEMINI_API_KEY` is set and Groq still fails after retries, fall back to `gemini-2.5-flash` via `google-genai`.
   - Never crash FastAPI on provider errors; return a clean error message.

---

## 5. Technical Gotchas (MUST FOLLOW)
- **Pinecone Serverless Deletion:** Pinecone Free Starter does NOT support `delete(filter=...)`. Use deterministic vector IDs: `{sanitized_filename}#p{page}_c{chunk_index}`. Delete old chunks via `index.list(prefix=f"{sanitized_filename}#", namespace=department)` + `index.delete(ids=..., namespace=department)`.
- **Root `.env` Loading:** `.env` lives in the repo root while backend code lives in `backend/`. Load `.env` in `backend/app/config.py` using `Path(__file__).resolve().parents[2] / ".env"`.
- **Database Tables (`backend/app/db/models.py`):**
  - `Document`: `id`, `filename`, `department`, `chunk_count`, `uploaded_at`
  - `Ticket`: `id`, `ticket_id` (unique string e.g. `TKT-HR-1042`), `department`, `user_query`, `summary`, `status` (default `"OPEN"`), `created_at`
  - `Feedback`: `id`, `thread_id`, `user_query`, `department`, `rating` (`"up"` / `"down"`), `comment`, `created_at`
- **CORS:** Allow `http://localhost:5173` and `http://127.0.0.1:5173`.

---

## 6. Target Folder Structure
```text
enterprise-agentic-rag/
├── AGENTS.md
├── .env                         # Local API keys (gitignored)
├── .env.example
├── README.md
├── sample_docs/                 # 4 short test PDFs (it, hr, finance, legal)
├── .opencode/
│   ├── agents/                  # Custom OpenCode subagents (reviewer.md, tester.md)
│   └── skills/                  # Custom OpenCode skills (groq-free-tier/SKILL.md)
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── db/                  # database.py, models.py, crud.py
│   │   ├── services/            # llm_client.py, vector_store.py, ingestion.py
│   │   ├── graph/               # state.py, nodes.py, workflow.py
│   │   └── api/                 # chat.py, admin.py, tickets.py
│   └── tests/                   # Pytest unit tests (mocked Groq, Pinecone, Tavily)
└── frontend/
    ├── package.json
    └── src/
        ├── components/          # ChatWindow, LiveAgentStepper, AdminUpload, TicketTable
        ├── pages/               # EmployeeChatPage, AdminDashboardPage
        └── services/api.ts
```

---

## 7. Phased Build Rules
- **NEVER build multiple phases at once.** Build only the exact phase requested.
- After every phase, run `uv run pytest` (backend) or `npm run build` (frontend), fix all failures, and report the exact output.

1. **Phase 1 — Backend Foundation:** `uv` project, `.env.example`, `config.py`, SQLite (`database.py`, `models.py`, `crud.py`), `llm_client.py` (3-model Groq split + retry + optional Gemini fallback), unit tests.
2. **Phase 2 — Pinecone Ingestion:** `fastembed` + Pinecone namespace client (`vector_store.py`), PDF page ingestion with prefix cleanup (`ingestion.py`), `/api/admin/upload`, `/api/admin/docs`, `/api/admin/docs/{doc_id}`, tests.
3. **Phase 3 — LangGraph Workflow:** `state.py`, `nodes.py`, `workflow.py` (clarification merge, routing, batch grade, max-2 rewrite, IT-only Tavily fallback, HR/Finance/Legal ticket escalation), mocked tests.
4. **Phase 4 — Streaming Chat & Tickets API:** `POST /api/chat/stream` (SSE live node steps), `POST /api/chat/feedback`, `/api/tickets` (list + resolve), API tests.
5. **Phase 5 — Minimalist React Frontend:** Clean Vite + React + Tailwind UI with 3 tabs (**Employee Chat**, **Admin KB Manager**, **Support Tickets**).
6. **Phase 6 — End-to-End Test & README:** Test all 4 departments + edge cases with sample PDFs and write a clear `README.md`.