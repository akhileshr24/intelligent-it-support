# API Reference — FastAPI & SSE Streaming

![FastAPI Endpoints and SSE Streaming Flow](./images/api.png)

## CORS Policy

- Allowed origins: `http://localhost:5173` and `http://127.0.0.1:5173`

---

## Admin Endpoints (`/api/admin`)

### `POST /api/admin/upload`
- **Content-Type:** `multipart/form-data` (`file`: `.pdf`, `department`: `it | hr | finance | legal`)
- **Behavior:** Extracts pages, chunks (`1200` chars, `150` overlap), embeds via `fastembed`, purges prior `{sanitized_filename}#` vectors, upserts to Pinecone namespace, and upserts the SQLite `document` row.
- **Response (`200`):** `{"doc_id": 1, "filename": "it_guide.pdf", "department": "it", "chunk_count": 5}`

### `GET /api/admin/docs`
- **Response (`200`):** List of `{id, filename, department, chunk_count, uploaded_at}` ordered by `uploaded_at` descending.

### `DELETE /api/admin/docs/{doc_id}`
- **Behavior:** Deletes matching prefix vectors from Pinecone namespace, then deletes the SQLite `document` row. Returns `404` if missing.

---

## Chat Endpoints (`/api/chat`)

### `POST /api/chat/stream`
- **Request (`application/json`):** `{"query": "How do I reset my VPN?", "thread_id": "optional-uuid"}`
- **Response (`text/event-stream`):**
  - `event: step` → `{"node": "assess_and_route", "department": "it", "retry_count": 0, "needs_clarification": false}`
  - `event: done` → `{"thread_id": "...", "department": "it", "needs_clarification": false, "answer": "...", "citations": [...], "ticket_id": null}`
  - `event: error` → `{"detail": "..."}`

### `POST /api/chat/feedback`
- **Request (`application/json`):** `{"thread_id": "...", "user_query": "...", "department": "it", "rating": "up", "comment": "..."}`
- **Response (`201`):** `{"status": "recorded", "feedback_id": 1}`

---

## Ticket Endpoints (`/api/tickets`)

### `GET /api/tickets`
- **Query params (optional):** `department`, `status` (`OPEN` | `CLOSED`)
- **Response (`200`):** List of `{id, ticket_id, department, user_query, summary, status, created_at}`

### `POST /api/tickets/{ticket_id}/resolve` (also `POST /api/tickets/{ticket_id}`)
- **Response (`200`):** `{"ticket_id": "TKT-HR-1A2B", "status": "CLOSED"}` (`404` if not found)

---

## Health Check

### `GET /health`
- **Response (`200`):** `{"status": "ok"}`
