---
name: database-skill
description: SQLite (SQLAlchemy) and Pinecone Serverless database rules for the Multi-Department Agentic Support Assistant, focused on WAL/concurrency safety, parameterized ORM queries, and prefix-based vector cleanup.
---

# Database Skill — SQLite (SQLAlchemy) & Pinecone Serverless

## 1. SQLite (`backend/app/db/`)

- **Connection & Concurrency:**
  - Use `connect_args={"check_same_thread": False, "timeout": 30}` on the SQLAlchemy SQLite engine (`backend/app.db`).
  - Enable `PRAGMA journal_mode=WAL;` and `PRAGMA foreign_keys=ON;` on connection if concurrent FastAPI requests write tickets/documents.
- **Models (`app/db/models.py` / `database.py`):**
  - `Document`: `id`, `filename` (indexed), `department` (`CHECK(department IN ('it','hr','finance','legal'))`), `chunk_count`, `uploaded_at` (UTC).
  - `Ticket`: `id`, `ticket_id` (`UNIQUE`, e.g. `TKT-HR-1A2B`), `department`, `user_query`, `summary`, `status` (default `"OPEN"`, `"CLOSED"`), `created_at` (UTC).
  - `Feedback`: `id`, `thread_id` (indexed), `user_query`, `department`, `rating` (`"up"` / `"down"`), `comment`, `created_at` (UTC).
- **Safety & Session Hygiene:**
  - Always use SQLAlchemy ORM / bound parameters — never interpolate user input into raw SQL.
  - Always close sessions in `finally:` blocks or FastAPI `Depends(get_db)` generators (`try ... yield ... finally: session.close()`).
  - Never commit `Document` rows if vector embedding or Pinecone upsert failed (`db.rollback()` on exception).

## 2. Pinecone Serverless (`app/services/vector_store.py`)

- **Index:** 1 Serverless index (`enterprise-support-kb`), `384` dimensions, `cosine` metric (`fastembed` `BAAI/bge-small-en-v1.5`).
- **Namespace Isolation:** Every upsert, list, delete, and query (`top_k=4`) must target exactly one namespace: `it`, `hr`, `finance`, or `legal`.
- **Deterministic Vector IDs & Deletion:**
  - Pinecone Free Starter does **not** support `delete(filter=...)`.
  - Format every vector ID as `{sanitized_filename}#p{page}_c{chunk_index}`.
  - Purge old chunks on re-upload or deletion via `index.list(prefix=f"{sanitized_filename}#", namespace=department)` followed by `index.delete(ids=..., namespace=department)`.
