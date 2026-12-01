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

## LangGraph Agentic Workflow (Mermaid Diagram)

```mermaid
flowchart TD
    %% State Reset & Clarification Merge
    subgraph STATE[State &amp; Clarification (SQLite Checkpointer)]
        direction LR
        RS[Turn Reset: retry_count=0, retrieved_docs=[], web_results=[], citations=[], ticket_id=None]:::state
        CM[Clarification Merge: merge previous vague query with new user reply]:::state
    end

    %% Assessment & Routing
    subgraph ROUTE[assess_and_route (GROQ_ROUTER_MODEL: openai/gpt-oss-20b)]
        direction LR
        VG{V Query Vague/Incomplete?}
        VG -- Yes -->|needs_clarification=True| PA[[Ask Clarifying Question]]:::route
        VG -- No -->|needs_clarification=False| PI[Pick Namespace: it / hr / finance / legal]:::route
    end

    %% Knowledge Base Retrieval
    subgraph RETRIEVE[retrieve_kb (Pinecone namespace search, top_k=4)]
        direction LR
        NS[Namespace Search: it / hr / finance / legal]:::retrieval
        CH[Return chunk text + metadata (source_file, page_number, department)]:::retrieval
    end

    %% Batch Grade Docs (Single LLM Call)
    subgraph GRADE[batch_grade_docs (GROQ_GRADER_MODEL: qwen/qwen3.8-27b)]
        direction LR
        GP[Grade ALL retrieved chunks in ONE call]:::grade
        JSON[Return JSON: {"relevant_indices": [...], "is_sufficient": bool}]:::grade
    end

    %% Conditional Loop: Rewrite & Re-retrieve
    subgraph LOOP[Conditional Loop: insufficient &amp; retry_count &lt; 2]
        direction LR
        RW[rewrite_query (GROQ_ROUTER_MODEL: openai/gpt-oss-20b)]:::loop
        RBR[Increment retry_count]:::loop
        RRL[Back to retrieve_kb]:::loop
    end

    %% Fallback Router Guardrail
    subgraph FALLBACK[fallback_router Guardrail]
        direction LR
        IS[department = "it"?]
        IS -- Yes --> WS[Tavily web_search (max_results=3)]:::fallback
        IS -- No --> HF[department in [hr, finance, legal]?]
        HF -- Yes --> DC[Direct create_ticket (block web search)]:::fallback
        HF -- No --> GC[Unclassified: fallback to create_ticket]:::fallback
    end

    %% Generate Answer
    subgraph ANSWER[generate_answer (GROQ_SMART_MODEL: openai/gpt-oss-120b)]
        direction LR
        GA[Produce concise answer grounded in approved chunks/web results]:::answer
        CI[Include inline citations (Source: filename.pdf Page N or web URL)]:::answer
    end

    %% Create Ticket
    subgraph TICKET[create_ticket]
        direction LR
        TS[Summarize issue (GROQ_ROUTER_MODEL)]:::ticket
        TK[Save to SQLite tickets table (ticket_id=TKT-HR-1042, department, user_query, summary, status=OPEN)]:::ticket
        TM[Return polite message with Ticket ID]:::ticket
    end

    %% Connections
    RS --> CM
    CM --> VG
    VG -- Yes --> PA
    VG -- No --> PI
    PI --> NS
    NS --> CH
    CH --> GP
    GP --> JSON
    JSON -- is_sufficient=True &amp; retry_count&lt;2 --> RW
    JSON -- is_sufficient=False &amp; retry_count>=2 --> HC[fallback_router]
    JSON -- is_sufficient=False &amp; retry_count&lt;2 --> RBR
    RBR --> RRL
    RRL --> NS
    NS --> CH
    CH --> GP
    GP --> JSON
    
    %% Fallback router connections
    HC --> IS
    IS -- Yes --> WS
    IS -- No --> HF
    WS --> GW[grade_web_results (GROQ_GRADER_MODEL: qwen/qwen3.8-27b)]:::grade
    GW -->|relevant--> GA
    GW -->|not relevant--> TK
    HF -- Yes --> DC
    HF -- No --> GC
    DC --> TK
    GC --> TK
    
    GA --> CI
    TK --> TM

    %% Style notes
    classDef state fill:#fff3e0,stroke:#fb8c00,stroke-width:2px;
    classDef route fill:#e3f2fd,stroke:#1976d2,stroke-width:2px;
    classDef retrieval fill:#e8f5e9,stroke:#388e3c,stroke-width:2px;
    classDef grade fill:#e8f5e9,stroke:#388e3c,stroke-width:2px;
    classDef loop fill:#fffde7,stroke:#f57f17,stroke-width:2px;
    classDef fallback fill:#f3e5f5,stroke:#8e24aa,stroke-width:2px;
    classDef answer fill:#e0f7fa,stroke:#00bcd4,stroke-width:2px;
    classDef ticket fill:#f1f8e9,stroke:#388e3c,stroke-width:2px;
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
