# Architecture — Multi-Department Agentic RAG

## End-to-End System Diagram

```mermaid
flowchart TD
    subgraph FE["Frontend — React + Vite + Tailwind"]
        CU["Chat UI"] -->|"SSE Stream"| Uvicorn["Uvicorn (FastAPI)"]
        FB["Feedback Button"] -->|"POST"| Uvicorn
        UB["Upload Button"] -->|"multipart/form-data"| Uvicorn
    end

    subgraph BE["Backend — FastAPI + Uvicorn + LangGraph"]
        REST["REST API Routes"] -->|"LLM calls"| LLM["LLM Client"]
        REST -->|"Thread state"| DB[("SQLite Checkpointer")]
        REST -->|"CRUD ops"| DocStore[("Document Store")]
        LLM -->|"Groq API"| Groq["Groq Free Tier"]
        LLM -->|"IT web search"| Tavily["Tavily Free API"]
        LLM -->|"Optional fallback"| Gemini["Google Gemini"]
    end

    subgraph VE["Vector DB — Pinecone Free Starter"]
        Pinecone[("Pinecone Index")]
        Embed["fastembed ONNX"] -->|"384-dim vectors"| Pinecone
        Search["retrieve_kb"] -->|"namespace search"| Pinecone
        Pinecone -->|"chunk text + meta"| Search
    end

    Uvicorn --> REST
    REST --> Embed
    REST --> Search


flowchart TD
    RS["Turn Reset: retry_count=0, docs=[], web=[], citations=[], ticket_id=None"]
    CM["Merge Vague Query with User Reply"]
    VG{"Query vague or incomplete?"}
    PA["Ask Clarifying Question"]
    PI["Pick Namespace: it / hr / finance / legal"]

    NS["Pinecone Search (top_k=4) in Target Namespace"]
    GP["Batch Grade All Chunks (qwen/qwen3.8-27b)"]
    SUFF{"Sufficient chunks?"}

    RC{"retry_count lt 2?"}
    RW["Rewrite Query (openai/gpt-oss-20b) & Increment retry_count"]

    IT_CHK{"Department == it?"}
    WS["Tavily Web Search (max_results=3)"]
    WG{"Web results relevant?"}

    GA["Generate Answer + Citations (openai/gpt-oss-120b)"]
    TK["Create Support Ticket in SQLite (TKT-DEPT-XXXX)"]

    RS --> CM --> VG
    VG -->|"Yes"| PA
    VG -->|"No"| PI --> NS --> GP --> SUFF

    SUFF -->|"Yes"| GA
    SUFF -->|"No"| RC
    RC -->|"Yes"| RW --> NS
    RC -->|"No"| IT_CHK

    IT_CHK -->|"Yes"| WS --> WG
    WG -->|"Yes"| GA
    WG -->|"No"| TK
    IT_CHK -->|"No (hr / finance / legal)"| TK    