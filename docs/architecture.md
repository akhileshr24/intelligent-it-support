# Architecture — TicketZero (Multi-Department Agentic RAG)

## End-to-End System Diagram (Mermaid)

```mermaid
flowchart TD
    subgraph FE["Frontend — React + Vite + Tailwind"]
        direction LR
        CU["Chat UI"] -->|"SSE Stream"| Uvicorn["Uvicorn (FastAPI)"]
        FB["Feedback Button"] -->|"POST"| Uvicorn
        UB["Upload Button"] -->|"multipart/form-data"| Uvicorn
    end

    subgraph BE["Backend — FastAPI + Uvicorn + LangGraph"]
        direction LR
        REST["REST API Routes"] -->|"LLM calls"| LLM["LLM Client"]
        REST -->|"Thread state"| DB[("SQLite Checkpointer")]
        REST -->|"CRUD ops"| DocStore[("SQLite Docs & Tickets")]
        LLM -->|"Groq API"| Groq["Groq Free Tier"]
        LLM -->|"IT web search"| Tavily["Tavily Free API"]
        LLM -->|"Optional fallback"| Gemini["Google Gemini"]
    end

    subgraph VE["Vector DB — Pinecone Free Starter"]
        direction LR
        Pinecone[("Pinecone Index")]:::ve
        Embed["fastembed ONNX"] -->|"384-dim vectors"| Pinecone
        Search["retrieve_kb"] -->|"namespace search"| Pinecone
        Pinecone -->|"chunk text + meta"| Search
    end

    Uvicorn --> REST
    REST --> Embed
    REST --> Search

    classDef ui fill:#e3f2fd,stroke:#1976d2,stroke-width:2px;
    classDef be fill:#e8f5e9,stroke:#388e3c,stroke-width:2px;
    classDef ve fill:#fff3e0,stroke:#fb8c00,stroke-width:2px;
