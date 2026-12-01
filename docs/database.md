# Database — SQLite & Pinecone Blueprint

## SQLite Table Definitions

### `document` table

| Column | Type | Constraints | Default | Description |
|---|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTOINCREMENT | — | Surrogate key |
| `filename` | TEXT | NOT NULL, indexed | — | Original uploaded PDF filename |
| `department` | TEXT | NOT NULL, CHECK(department IN ('it','hr','finance','legal')), indexed | — | Isolated Pinecone namespace |
| `chunk_count` | INTEGER | NOT NULL | 0 | Total chunks stored in Pinecone |
| `uploaded_at` | DATETIME | NOT NULL | `CURRENT_TIMESTAMP` | UTC upload timestamp |

### `ticket` table

| Column | Type | Constraints | Default | Description |
|---|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTOINCREMENT | — | Surrogate key |
| `ticket_id` | TEXT | UNIQUE, NOT NULL | —| e.g. `TKT-HR-1042` |
| `department` | TEXT | NOT NULL, CHECK(department IN ('it','hr','finance','legal')) | — | Routing department |
| `user_query` | TEXT | NOT NULL | — | Original user question |
| `summary` | TEXT | NOT NULL | — | LLM-generated issue summary |
| `status` | TEXT | NOT NULL, CHECK(status IN ('OPEN','RESOLVED')), default 'OPEN' | — | Ticket lifecycle state |
| `created_at` | DATETIME | NOT NULL | `CURRENT_TIMESTAMP` | UTC creation time |

### `feedback` table

| Column | Type | Constraints | Default | Description |
|---|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY, AUTOINCREMENT | — | Surrogate key |
| `thread_id` | TEXT | NOT NULL, indexed | — | LangGraph thread identifier |
| `user_query` | TEXT | NOT NULL | — | Cached user question |
| `department` | TEXT | NOT NULL, CHECK(department IN ('it','hr','finance','legal')) | — | Department context |
| `rating` | TEXT | NOT NULL, CHECK(rating IN ('up','down')) | — | User up/down vote |
| `comment` | TEXT | — | — | Optional free-text comment |
| `created_at` | DATETIME | NOT NULL | `CURRENT_TIMESTAMP` | UTC feedback timestamp |

## Mermaid ER Diagram

```mermaid
erDiagram
    DOCUMENT {
        int id PK
        text filename NOT NULL
        text department NOT NULL
        int chunk_count DEFAULT 0
        datetime uploaded_at DEFAULT CURRENT_TIMESTAMP
    }
    TICKET {
        int id PK
        text ticket_id UNIQUE NOT NULL
        text department NOT NULL
        text user_query NOT NULL
        text summary NOT NULL
        text status DEFAULT "OPEN"
        datetime created_at DEFAULT CURRENT_TIMESTAMP
    }
    FEEDBACK {
        int id PK
        text thread_id NOT NULL
        text user_query NOT NULL
        text department NOT NULL
        text rating NOT NULL
        text comment
        datetime created_at DEFAULT CURRENT_TIMESTAMP
    }
    DOCUMENT ||--o{ TICKET : "references"
    FEEDBACK ||--o{ TICKET : "linked to"
```

## LangGraph SQLite Checkpointer — Turn Reset Logic

| Action | Code / Trigger | State Variable |
|---|---|---|
| **New user turn** (same `thread_id`) | `app.start_new_turn(thread_id)` | `retry_count = 0`<br>`retrieved_docs = []`<br>`web_results = []`<br>`citations = []`<br>`ticket_id = None` |
| **Previous turn ended with `needs_clarification = True`** | LangGraph checkpoint resume | Merge previous vague query + current follow-up before `assess_and_route` |
| **Checkpointer persist** | After each node writes state | Saves full `State` dict to SQLite row keyed by `thread_id` |
| **Read on turn start** | `session = checkpointer.get(...) if thread_id else None` | Restores prior state or creates fresh state |

**Key invariant:** On every new turn, all retrieval/generation counters are zeroed out **before** `assess_and_route` runs, ensuring prior failure state does not leak.

## Pinecone Serverless Layout

| Property | Value |
|---|---|
| **Index** | 1 serverless index |
| **Dimensions** | 384 (matching `fastembed` `BAAI/bge-small-en-v1.5`) |
| **Metric** | cosine |
| **Namespaces** | 4 isolated: `it`, `hr`, `finance`, `legal` |
| ** Isolation** | Queries scoped to one namespace; no cross-namespace leakage |
| **Vector ID format** | `{sanitized_filename}#p{page}_c{chunk_index}` |
| **Example ID** | `it-report#p3_c2` → "IT report, page 3, chunk 2" |
| **Deletion pattern** | **NO** `delete(filter=...)` (Free Starter unsupported)<br>→ List via `index.list(prefix="it-report#", namespace="it")`<br>→ Delete each ID individually: `index.delete(ids=["it-report#p3_c2"], namespace="it")` |
| **Metadata per chunk** | `source_file`, `page_number`, `department` (stored as namespace-qualified metadata) |
