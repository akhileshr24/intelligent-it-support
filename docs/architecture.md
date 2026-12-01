# Architecture — Multi-Department Agentic RAG

## End-to-End System Diagram (Mermaid)

```mermaid
flowchart TD
    %% UI Layer
    subgraph FE[Frontend — React + Vite + Tailwind]
        direction LR
        CU[Chat UI] -- SSE Stream -->|HTTP long-poll| Uvicorn<br/>(FastAPI)
        FB[Feedback Button] -->|POST| Uvicorn
        UB[Upload Button] -->|multipart/form-data| Uvicorn
    end

    %% Backend Layer
    subgraph BE[Backend — FastAPI + Uvicorn + LangGraph]
        direction LR
        REST[REST API Routes] -->|REST calls| LLM[LLM Client]
        REST -->|SQLite queries| DB[(SQLite Checkpointer)]
        REST -->|CRUD ops| DocStore[(Document Store)]
        LLM -->|Groq API calls| Groq[Groq Free Tier]
        LLM -->|Tavily API calls| Tavily[Tavily Free API]
        LLM -->|Gemini fallback| Gemini[Google Gemini (optional)]
    end

    %% Vector Layer
    subgraph VE[Vector DB — Pinecone Free Starter]
        direction LR
        Pinecone[(Pinecone Index)]:::pinecone
        Embed[fastembed ONNX] -->|384-dim vectors| Pinecone
        Search[retrieve_kb] -->|namespace search| Pinecone
        Pinecone -->|chunk text + meta| Embed
    end

    %% Style notes
    classDef ui fill:#e3f2fd,stroke:#1976d2,stroke-width:2px;
    classDef be fill:#e8f5e9,stroke:#388e3c,stroke-width:2px;
    classDef ve fill:#fff3e0,stroke:#fb8c00,stroke-width:2px;
```

## Component Responsibilities

| Layer | Component | Free-Tier Tech | Key Contract |
|---|---|---|---|
| **Frontend** | React Chat UI | Vite + TypeScript + Tailwind | Sends `user_query`; receives SSE stream of `{step, type, data, citations, ticket, done}` |
| **Backend** | FastAPI + LangGraph | Python 3.12, Uvicorn, SQLAlchemy | 12 endpoints (admin, chat, tickets); validates Groq rate limits |
| **Workflow** | LangGraph state machine | `checkpointer=SQLiteHandler()` | Persists `thread_id`; resets `retry_count=0` on new turn |
| **LLM** | 3-model Groq split | `gpt-oss-20b`, `qwen3.8-27b`, `gpt-oss-120b` | Router/grader/smart; `reasoning_effort="low"`; `max_tokens=400` |
| **Embeddings** | fastembed ONNX | `BAAI/bge-small-en-v1.5`, 384 dims | On CPU; no PyTorch installed |
| **Vector DB** | Pinecone Free Starter | 1 index, 384 dims, cosine metric, 4 namespaces | Deterministic IDs: `{sanitized_filename}#p{page}_c{chunk_index}` |
| **Web Search** | Tavily Free API | 3 results max | **IT only**; blocked for HR/Finance/Legal |
| **Fallback** | Google Gemini | `gemini-2.5-flash` via `google-genai` | Only if `GEMINI_API_KEY` set AND Groq fails after retries |
