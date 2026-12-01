---
name: groq-free-tier
description: Rules for writing rate-limit-safe Groq Free Tier LLM code using gpt-oss-20b, qwen3.8-27b, and gpt-oss-120b.
---
# Groq Free Tier Implementation Rules

When writing or modifying LLM prompts, clients, or LangGraph nodes:
1. Use `GROQ_ROUTER_MODEL` (`openai/gpt-oss-20b`) for routing, query rewriting, and ticket summaries.
2. Use `GROQ_GRADER_MODEL` (`qwen/qwen3.8-27b`) for single-call batch grading of KB chunks and web results.
3. Use `GROQ_SMART_MODEL` (`openai/gpt-oss-120b`) ONLY for final answer generation.
4. Pass `reasoning_effort="low"` on router/grader calls and set `max_tokens=400` for JSON responses.
5. Always strip `<think>...</think>` tags before running `json.loads()`.
6. Keep prompts under ~1,500 tokens total by truncating graded chunks to 900 chars max and `top_k=4`.
7. Retry HTTP 429 errors up to 3 times (`2s -> 5s -> 10s`) before falling back to `gemini-2.5-flash` (if `GEMINI_API_KEY` is configured).