"""3-model Groq Free Tier client with retry and optional Gemini fallback."""

import json
import logging
import os
import re
import time

import groq
from google import genai as google_genai

from app.config import settings

logger = logging.getLogger(__name__)

# 3-way model split for Groq Free Tier (8,000 TPM per model)
ROUTER_MODEL = settings.groq_router_model or "openai/gpt-oss-20b"
GRADER_MODEL = settings.groq_grader_model or "qwen/qwen3.8-27b"
SMART_MODEL = settings.groq_smart_model or "openai/gpt-oss-120b"

REASONING_EFFORT = "low"
MAX_TOKENS = 400
RETRY_BACKOFF = [2, 5, 10]  # seconds


class GroqClient:
    """Wrapper around Groq 3-model split with backoff retry and Gemini fallback."""

    def __init__(self):
        groq_key = settings.groq_api_key or os.getenv("GROQ_API_KEY", "")
        gemini_key = settings.gemini_api_key or os.getenv("GEMINI_API_KEY", "")

        self.groq_client = groq.Groq(api_key=groq_key)
        self.gemini_client = None
        self.use_gemini = bool(gemini_key)

        if self.use_gemini:
            try:
                self.gemini_client = google_genai.Client(api_key=gemini_key)
            except Exception:
                self.use_gemini = False

    def _strip_thinking_tags(self, text: str) -> str:
        """Strip <think>...</think> blocks and markdown code fences before JSON parsing."""
        cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
        cleaned = cleaned.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        return cleaned.strip()

    def _call_with_retry(
        self,
        model: str,
        messages: list[dict],
        temperature: float = 0.0,
        max_tokens: int = MAX_TOKENS,
        use_reasoning_effort: bool = True,
        **kwargs,
    ):
        """Call Groq API with backoff retry (2s -> 5s -> 10s) on HTTP 429 / RateLimitError."""
        params: dict = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            **kwargs,
        }
        if use_reasoning_effort:
            params["reasoning_effort"] = REASONING_EFFORT

        for delay in (*RETRY_BACKOFF, None):
            try:
                return self.groq_client.chat.completions.create(**params)
            except Exception as e:
                is_rate_limit = "429" in str(e) or "RateLimitError" in type(e).__name__
                if is_rate_limit and delay is not None:
                    time.sleep(delay)
                    continue
                raise

    def _chat_text(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = MAX_TOKENS,
        use_reasoning_effort: bool = True,
        **kwargs,
    ) -> str:
        """Run a chat completion on Groq, falling back to Gemini if configured."""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        try:
            response = self._call_with_retry(
                model=model,
                messages=messages,
                max_tokens=max_tokens,
                use_reasoning_effort=use_reasoning_effort,
                **kwargs,
            )
            content = response.choices[0].message.content or ""
            return self._strip_thinking_tags(content)
        except Exception as e:
            if self.use_gemini and self.gemini_client is not None:
                logger.warning("Groq call failed (%s); falling back to Gemini.", e)
                prompt = f"{system_prompt}\n\n{user_prompt}".strip()
                return self.gemini_generate(prompt).strip()
            raise

    def chat_router(self, system_prompt: str, user_prompt: str, **kwargs) -> str:
        """Run routing, query rewriting, or ticket summarization on ROUTER_MODEL."""
        return self._chat_text(ROUTER_MODEL, system_prompt, user_prompt, **kwargs)

    def grade_chunks(self, chunks_text: list[str], question: str) -> dict:
        """Grade all chunks in ONE single LLM call.

        Returns {"relevant_indices": [...], "is_sufficient": bool}.
        """
        chunks_summary = "\n".join(
            f"Chunk {i}: {chunk[:900]}" for i, chunk in enumerate(chunks_text)
        )
        system_prompt = (
            "You are a relevance grader. Given a user question and retrieved chunks, "
            "grade each chunk's relevance.\n"
            'Return STRICT JSON only: {"relevant_indices": [0, 2], "is_sufficient": true}\n'
            "No extra text."
        )
        user_prompt = f"Question: {question}\n\nChunks:\n{chunks_summary}"

        raw_text = self._chat_text(
            GRADER_MODEL,
            system_prompt,
            user_prompt,
            max_tokens=MAX_TOKENS,
            use_reasoning_effort=True,
        )
        clean_response = self._strip_thinking_tags(raw_text)
        try:
            return json.loads(clean_response)
        except json.JSONDecodeError:
            start = clean_response.find("{")
            end = clean_response.rfind("}") + 1
            if start >= 0 and end > start:
                return json.loads(clean_response[start:end])
            raise ValueError(f"Could not parse grading JSON from: {clean_response[:200]}")

    def generate_answer(self, context: str, question: str) -> str:
        """Generate final grounded answer using SMART_MODEL."""
        system_prompt = (
            "You are a helpful assistant for the Multi-Department Agentic RAG app.\n"
            "Write a concise answer strictly grounded in the provided context.\n"
            "Always include inline citations (Source: <filename>.pdf (Page <N>) or web URL).\n"
            "Never hallucinate. If the answer is not in the context, say so."
        )
        user_prompt = f"Context:\n{context}\n\nQuestion: {question}"
        return self._chat_text(
            SMART_MODEL,
            system_prompt,
            user_prompt,
            max_tokens=800,
            use_reasoning_effort=False,
        )

    def gemini_generate(self, prompt: str) -> str:
        """Fallback generation using Google Gemini."""
        if not self.gemini_client:
            raise RuntimeError("Gemini client not initialized")
        response = self.gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        return response.text or ""
