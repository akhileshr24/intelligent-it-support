# LangGraph Workflow — Multi-Department Agentic RAG

![LangGraph Agentic RAG Workflow](./images/workflow.png)

## Node-by-Node Execution

1. **Turn Reset & Clarification Merge (`build_turn_input`)**
   - Resets `retry_count = 0`, `retrieved_docs = []`, `web_results = []`, `citations = []`, and `ticket_id = None` on every new turn.
   - If the previous turn on the same `thread_id` paused with `needs_clarification = True`, merges the prior vague query with the user's follow-up before routing.
2. **`assess_and_route` (`openai/gpt-oss-20b`)**
   - If the query is vague/incomplete, sets `needs_clarification = True`, returns one short follow-up question, and pauses the turn (`END`).
   - Otherwise selects exactly one department namespace: `it`, `hr`, `finance`, or `legal`.
3. **`retrieve_kb`**
   - Embeds the query via `fastembed` (`384` dims) and queries Pinecone **only** inside the chosen department namespace (`top_k = 4`).
4. **`batch_grade_docs` (`qwen/qwen3.8-27b`)**
   - Grades all retrieved chunks in **one single LLM call**, returning `{"relevant_indices": [...], "is_sufficient": bool}`.
5. **Conditional Routing After Grading**
   - `is_sufficient == True` → `generate_answer`
   - `is_sufficient == False` and `retry_count < 2` → `rewrite_query` (`openai/gpt-oss-20b`, increments `retry_count`) → loops back to `retrieve_kb`
   - `is_sufficient == False` and `retry_count >= 2` → `fallback_router`
6. **`fallback_router` (Department Guardrail)**
   - `department == "it"` → `web_search` (Tavily, `max_results=3`) → `grade_web_results` (`qwen/qwen3.8-27b`) → if relevant, `generate_answer` (with URL citations); else `create_ticket`.
   - `department in {"hr", "finance", "legal"}` → **blocks web search** and routes directly to `create_ticket`.
7. **`generate_answer` (`openai/gpt-oss-120b`)**
   - Writes a concise response strictly grounded in approved chunks or IT web results with inline citations (`Source: <filename>.pdf (Page <N>)` or URL).
8. **`create_ticket`**
   - Summarizes the unresolved issue (`openai/gpt-oss-20b`), saves a `TKT-{DEPT}-XXXX` record to SQLite, and returns the Ticket ID.
