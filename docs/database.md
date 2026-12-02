# Database & Vector Store — SQLite & Pinecone

![SQLite Schema and Pinecone Vector Store](./images/database.png)

## SQLite Tables (`backend/app.db`)

### `document`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY` | Auto-increment ID |
| `filename` | `VARCHAR(256)` | `NOT NULL, INDEX` | Original PDF filename |
| `department` | `VARCHAR(20)` | `NOT NULL, CHECK(department IN ('it','hr','finance','legal'))` | Target department namespace |
| `chunk_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | Number of chunks indexed in Pinecone |
| `uploaded_at` | `DATETIME` | `NOT NULL` | UTC upload timestamp |

### `ticket`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY` | Auto-increment ID |
| `ticket_id` | `VARCHAR(32)` | `UNIQUE, NOT NULL` | Ticket code (e.g. `TKT-HR-1A2B`) |
| `department` | `VARCHAR(20)` | `NOT NULL, CHECK(department IN ('it','hr','finance','legal'))` | Department queue |
| `user_query` | `TEXT` | `NOT NULL` | Original employee question |
| `summary` | `TEXT` | `NOT NULL` | Router-generated one-sentence summary |
| `status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'OPEN'` | `OPEN` or `CLOSED` |
| `created_at` | `DATETIME` | `NOT NULL` | UTC creation timestamp |

### `feedback`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY` | Auto-increment ID |
| `thread_id` | `VARCHAR(128)` | `NOT NULL, INDEX` | Conversation thread ID |
| `user_query` | `TEXT` | `NOT NULL` | User question |
| `department` | `VARCHAR(20)` | `NOT NULL, CHECK(department IN ('it','hr','finance','legal'))` | Department context |
| `rating` | `VARCHAR(10)` | `NOT NULL` | `"up"` or `"down"` |
| `comment` | `TEXT` | `NULL` | Optional comment |
| `created_at` | `DATETIME` | `NOT NULL` | UTC timestamp |

---

## Pinecone Serverless (`enterprise-support-kb`)

- **Specs:** `384` dimensions, `cosine` metric, `aws / us-east-1`
- **Namespaces:** `it`, `hr`, `finance`, `legal` (strictly isolated per query)
- **Deterministic Vector IDs:** `{sanitized_filename}#p{page}_c{chunk_index}`
- **Re-upload / Delete:** Because Pinecone Free Starter does not support `delete(filter=...)`, old chunks are removed via:
  1. `index.list(prefix=f"{sanitized_filename}#", namespace=department)`
  2. `index.delete(ids=matched_ids, namespace=department)`
