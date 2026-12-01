# API — FastAPI Reference

## CORS Rules (Must Follow)

- Allow only: `http://localhost:5173` and `http://127.0.0.1:5173`
- All other origins blocked
- Credentials permitted for allowed origins only

---

## Admin Endpoints

### `POST /api/admin/upload`

Upload a department PDF (`it`, `hr`, `finance`, `legal`). Old chunks of the same filename are purged from Pinecone before new chunks are added.

**Request:**

```http
Content-Type: multipart/form-data

body:
  - filename: file (PDF)
  - department: "it" / "hr" / "finance" / "legal"
```

**Response (200):**

```json
{
  "doc_id": "d1b9c8e4-5e3a-4f2a-b2c1-8d9e0f1a2c3b",
  "filename": "it-report.pdf",
  "department": "it",
  "chunks_inserted": 5,
  "message": "it-report.pdf uploaded with 5 chunks"
}
```

---

### `GET /api/admin/docs`

List all documents in the SQLite registry.

**Response (200):**

```json
{
  "documents": [
    {
      "id": 1,
      "filename": "it-report.pdf",
      "department": "it",
      "chunk_count": 5,
      "uploaded_at": "2026-01-15T10:30:00Z"
    }
  ],
  "total": 1
}
```

---

### `DELETE /api/admin/docs/{doc_id}`

Delete a document by its SQLite ID. Purges all Pinecone chunks matching that filename from the correct namespace.

**Response (200):**

```json
{
  "deleted": true,
  "message": "it-report.pdf removed from KB and Pinecone"
}
```

---

## Chat Endpoints

### `POST /api/chat/stream`

Stream live agent steps via Server-Sent Events (SSE). Client connects and receives one event per node execution, ending with `done: true`.

**WebSocket / SSE connection:** `GET /api/chat/stream?thread_id=abc123`

**Request:**

```json
{
  "user_query": "my laptop won't charge",
  "thread_id": "thread-abc"
}
```

**SSE Event Format** (one event per line, `data: <JSON>`):

| Event | Field | Type | Description |
|---|---|---|---|
| `step_start` | `step` | string | e.g. `"assess_and_route"` |
| `token` | `token` | string | partial answer chunk (for streaming) |
| `answer_complete` | `answer` | string | full generated answer |
| `citations` | `citations` | array[string] | e.g. `["it-report.pdf (Page 3)", "https://tavily.com/..."]` |
| `ticket_created` | `ticket` | object | `{ticket_id, department, summary}` (if ticket was created) |
| `error` | `error` | string | clean error message (never stack trace) |
| `done` | `done` | boolean | `true` = stream complete |

**Example SSE stream:**

```
data: {"step":"assess_and_route","thread_id":"t1"}
data: {"retrieved_docs":[{"source_file":"it-report.pdf","page_number":3,"department":"it"}]}
data: {"step":"retrieve_kb","top_k":4}
data: {"step":"batch_grade_docs","relevant_indices":[0,2],"is_sufficient":true}
data: {"step":"generate_answer","answer":"The battery may need replacement.","citations":["it-report.pdf (Page 3)"]}
data: {"done":true}
```

---

### `POST /api/chat/feedback`

Submit user feedback on a generated answer.

**Request:**

```json
{
  "thread_id": "thread-abc",
  "user_query": "my laptop won't charge",
  "rating": "down",   // "up" or "down"
  "comment": " answer was wrong"
}
```

**Response (200):**

```json
{ "status": "recorded", "feedback_id": 42 }
```

---

## Tickets Endpoints

### `GET /api/tickets`

List all tickets (optionally filter by department or status).

**Query params:** `?department=it&status=OPEN`

**Response (200):**

```json
{
  "tickets": [
    {
      "ticket_id": "TKT-HR-1042",
      "department": "hr",
      "user_query": "employee complaint about pay",
      "summary": "Underpayment claim submitted on 2026-01-10",
      "status": "OPEN",
      "created_at": "2026-01-15T14:20:00Z"
    }
  ],
  "total": 1
}
```

---

### `PATCH /api/tickets/{ticket_id}`

Update ticket status (e.g., mark RESOLVED). Only `status` field is updatable.

**Request:**

```json
{
  "status": "RESOLVED"
}
```

**Response (200):**

```json
{
  "ticket_id": "TKT-HR-1042",
  "status": "RESOLVED",
  "updated_at": "2026-01-20T09:15:00Z"
}
```

---

## Error Handling Format

All endpoints return JSON errors with this shape:

```json
{
  "error": "descriptive message for the user",
  "detail": "optional technical detail (hidden in production)",
  "type": "ValidationError | RateLimitError | NotFoundError | ProviderError"
}
```

### Groq 429 Rate-Limit Handling (in `llm_client.py`)

1. On HTTP 429 or `RateLimitError`: wait and retry
2. Backoff sequence: `2s → 5s → 10s` (max 3 attempts)
3. If still failing and `GEMINI_API_KEY` is set → fall back to `gemini-2.5-flash` via `google-genai`
4. On final failure: return SSE event `{"error": "Service temporarily unavailable. Please try again in a moment.", "done": true}`
5. FastAPI never crashes on provider errors; always returns clean error JSON

---

## Summary Table

| Endpoint | Method | Purpose | Free-Tier Safe |
|---|---|---|---|
| `/api/admin/upload` | POST | Upload PDF, purge old chunks, re-embed | ✓ |
| `/api/admin/docs` | GET | List registry documents | ✓ |
| `/api/admin/docs/{doc_id}` | DELETE | Remove doc + Pinecone chunks | ✓ |
| `/api/chat/stream` | POST | SSE live agent steps | ✓ |
| `/api/chat/feedback` | POST | User up/down feedback | ✓ |
| `/api/tickets` | GET | List tickets, filter by dept/status | ✓ |
| `/api/tickets/{ticket_id}` | PATCH | Resolve / update ticket status | ✓ |
