"""3-model Groq Free Tier client with retry and Gemini fallback."""
import time
import json
import os
import re
from typing import Optional

import groq
from google import genai as google_genai


# Model constants (3-way split)
ROUTER_MODEL = "openai/gpt-oss-20b"
GRADER_MODEL = "qwen/qwen3.8-27b"
SMART_MODEL = "openai/gpt-oss-120b"

REASONING_EFFORT = "low"
MAX_TOKENS = 400

RETRY_BACKOFF = [2, 5, 10]  # seconds


class GroqClient:
    """Wrapper with retry logic and Gemini fallback."""

    def __init__(self):
        self.groq_client = groq.Groq(api_key=os.getenv("GROQ_API_KEY", ""))
        self.gemini_client = None
        self.use_gemini = bool(os.getenv("GEMINI_API_KEY", ""))

        if self.use_gemini:
            try:
                self.gemini_client = google_genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
            except Exception:
                self.use_gemini = False

    def _strip_thinking_tags(self, text: str) -> str:
        """Strip reasoning/thinking tags before JSON parsing."""
        s = text
        # Strip common thinking tag formats
        # Strip ``` code block markers
        while "```" in s:
            s = s.replace("```", "", 1)
        # Strip $...$ thinking markers (single)
        s = s.replace("$", "")
        # Strip $$...$$ thinking markers (double)
        s = s.replace("$$", "")
        # Strip resolve any markers
        s = s.replace("resolve any", "")
        return s.strip()

    def _call_with_retry(self, model: str, messages: list, temperature: float = 1.0, **kwargs):
        """Call Groq API with exponential backoff on 429."""
        last_error = None
        for i, delay in enumerate(RETRY_BACKOFF):
            try:
                response = self.groq_client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    reasoning_effort=REASONING_EFFORT,
                    max_tokens=MAX_TOKENS,
                    **kwargs,
                )
                return response
            except Exception as e:
                last_error = e
                if "429" in str(e) or "RateLimitError" in type(e).__name__:
                    if i < len(RETRY_BACKOFF) - 1:
                        time.sleep(delay)
                        continue
                raise last_error
        raise last_error

    def chat_router(self, system_prompt: str, user_prompt: str, **kwargs) -> str:
        """Route using the Groq router model."""
        response = self._call_with_retry(
            ROUTER_MODEL,
            [{"role": "system", "content": system_prompt},
             {"role": "user", "content": user_prompt}],
            **kwargs,
        )
        return response.choices[0].message.content.strip()

    def grade_chunks(self, chunks_text: list[str], question: str) -> dict:
        """Grade chunks in a single batch call. Returns {"relevant_indices": [...], "is_sufficient": bool}."""
        chunks_summary = "\n".join(f"Chunk {i}: {chunk[:900]}" for i, chunk in enumerate(chunks_text))
        system_prompt = """You are a relevance grader. Given a user question and retrieved chunks, grade each chunk's relevance to the question.
Return STRICT JSON only: {"relevant_indices": [0, 2], "is_sufficient": true}
Do not include any reasoning, text before or after the JSON, or thinking tags."""
        user_prompt = f"Question: {question}\n\nChunks:\n{chunks_summary}"
        response = self._call_with_retry(
            GRADER_MODEL,
            [{"role": "system", "content": system_prompt},
             {"role": "user", "content": user_prompt}],
        )
        clean_response = self._strip_thinking_tags(response.content if hasattr(response, "content") else response)
        try:
            result = json.loads(clean_response)
        except json.JSONDecodeError:
            start = clean_response.find("{")
            end = clean_response.rfind("}") + 1
            if start >= 0 and end > start:
                result = json.loads(clean_response[start:end])
            else:
                raise ValueError(f"Could not parse grading JSON from: {clean_response[:200]}")
        return result

    def generate_answer(self, context: str, question: str) -> str:
        """Generate final answer using the smart model."""
        system_prompt = """You are an assistant for the Multi-Department Agentic RAG app.
Write a concise answer strictly grounded in the provided context.
Always include inline citations (Source: <filename>.pdf (Page <N>)).
Never hallucinate. If the answer is not in the context, say so."""
        user_prompt = f"Context:\n{context}\n\nQuestion: {question}"
        response = self._call_with_retry(
            SMART_MODEL,
            [{"role": "system", "content": system_prompt},
             {"role": "user", "content": user_prompt}],
        )
        return response.choices[0].message.content.strip()

    def gemini_generate(self, prompt: str) -> str:
        """Fallback generation using Google Gemini."""
        if not self.gemini_client:
            raise RuntimeError("Gemini client not initialized")
        response = self.gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        return response.text