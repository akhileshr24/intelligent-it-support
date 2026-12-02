---
name: groq-free-tier
description: Rules for writing rate-limit-safe Groq Free Tier LLM code using gpt-oss-20b, qwen3.8-27b, and gpt-oss-120b.
---

# Groq Free Tier Implementation Rules

When writing or modifying LLM prompts, clients, or LangGraph nodes:

1. Use `GROQ_ROUTER_MODEL` (`openai/gpt-oss-20b`) for `assess_and_route`, `rewrite_query`, and ticket summaries.
2. Use `GROQ_GRADER_MODEL` (`qwen/qwen3.8-27b`) for single-call batch grading (`batch_grade_docs`, `grade_web_results`).
3. Use `GROQ_SMART_MODEL` (`openai/gpt-oss-120b`) only for `generate_answer`.
4. Pass `reasoning_effort="low"` on router/grader calls and `max_tokens=400` for JSON grading calls.
5. Always strip `<think>...</think>` tags and markdown fences before `json.loads()`.
6. Keep prompts compact (`top_k=4`, chunk size `1200` chars with `150` overlap, graded chunks truncated to `900` chars).
7. Retry HTTP `429` / `RateLimitError` with backoff (`2s -> 5s -> 10s`), falling back to `gemini-2.5-flash` if `GEMINI_API_KEY` is set.
