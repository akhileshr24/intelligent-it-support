"""LangGraph node implementations for the Multi-Department Agentic RAG workflow."""

import json
import logging
import uuid
from typing import Any

import httpx

from app.config import settings
from app.db.crud import create_ticket as crud_create_ticket
from app.graph.state import GraphState
from app.services.llm_client import GroqClient
from app.services.vector_store import ALLOWED_DEPARTMENTS, query_namespace

logger = logging.getLogger(__name__)

_client = GroqClient()


def _get_client() -> GroqClient:
    return _client


def assess_and_route(state: GraphState) -> dict[str, Any]:
    """Assess clarity and route to one department: it, hr, finance, or legal."""
    query = (state.get("user_query") or "").strip()
    if not query:
        return {
            "needs_clarification": True,
            "clarification_question": "Could you please describe your question or issue?",
            "answer": "Could you please describe your question or issue?",
            "previous_query": "",
        }

    system_prompt = (
        "You are an enterprise support router. Classify the user's question.\n"
        "Departments: it (tech, laptop, VPN, software, access), hr (leave, benefits, payroll, onboarding), "
        "finance (expenses, invoices, reimbursement, budget), legal (contracts, NDA, compliance, privacy).\n"
        "If the query is too vague to act on (e.g. 'My laptop isn't working' with no symptom or detail, or a single word), "
        'set needs_clarification=true and ask ONE short follow-up question.\n'
        "Return STRICT JSON only:\n"
        '{"needs_clarification": false, "clarification_question": "", "department": "it"}'
    )

    try:
        raw = _get_client().chat_router(system_prompt=system_prompt, user_prompt=query)
        cleaned = _get_client()._strip_thinking_tags(raw)
        start, end = cleaned.find("{"), cleaned.rfind("}") + 1
        data = json.loads(cleaned[start:end] if start >= 0 and end > start else cleaned)
    except Exception as e:
        logger.warning("assess_and_route LLM failed (%s); defaulting to IT", e)
        return {
            "needs_clarification": False,
            "clarification_question": "",
            "department": "it",
        }

    needs_clarification = bool(data.get("needs_clarification", False))
    if needs_clarification:
        question = (data.get("clarification_question") or "Could you share a few more details about your request?").strip()
        return {
            "needs_clarification": True,
            "clarification_question": question,
            "answer": question,
            "previous_query": query,
            "department": "",
        }

    dept = str(data.get("department", "it")).lower().strip()
    if dept not in ALLOWED_DEPARTMENTS:
        dept = "it"

    return {
        "needs_clarification": False,
        "clarification_question": "",
        "department": dept,
    }


def retrieve_kb(state: GraphState) -> dict[str, Any]:
    """Search Pinecone ONLY inside the chosen department namespace (top_k = 4)."""
    department = state.get("department") or "it"
    if department not in ALLOWED_DEPARTMENTS:
        department = "it"
    query = state.get("user_query") or ""

    try:
        docs = query_namespace(query_text=query, department=department, top_k=4)
    except Exception as e:
        logger.error("Pinecone query failed for dept=%s: %s", department, e)
        docs = []

    return {"retrieved_docs": docs}


def batch_grade_docs(state: GraphState) -> dict[str, Any]:
    """Grade ALL retrieved chunks in ONE single LLM call."""
    docs = state.get("retrieved_docs") or []
    query = state.get("user_query") or ""

    if not docs:
        return {"is_sufficient": False, "relevant_indices": []}

    chunks_text = [doc.get("chunk_text", "") for doc in docs]
    try:
        result = _get_client().grade_chunks(chunks_text=chunks_text, question=query)
        raw_indices = result.get("relevant_indices", [])
        relevant_indices = [i for i in raw_indices if isinstance(i, int) and 0 <= i < len(docs)]
        is_sufficient = bool(result.get("is_sufficient", False)) and len(relevant_indices) > 0
        return {
            "is_sufficient": is_sufficient,
            "relevant_indices": relevant_indices,
        }
    except Exception as e:
        logger.error("batch_grade_docs failed: %s", e)
        return {"is_sufficient": False, "relevant_indices": []}


def rewrite_query(state: GraphState) -> dict[str, Any]:
    """Rewrite query using ROUTER_MODEL and increment retry_count (max 2)."""
    query = state.get("user_query") or ""
    retry_count = int(state.get("retry_count") or 0) + 1

    system_prompt = (
        "Rewrite the user's question into a clearer, keyword-rich search query for internal company policy documents. "
        "Return ONLY the rewritten query text."
    )
    try:
        rewritten = _get_client().chat_router(system_prompt=system_prompt, user_prompt=query)
        new_query = rewritten.strip() or query
    except Exception as e:
        logger.warning("rewrite_query failed (%s); keeping original query", e)
        new_query = query

    return {"user_query": new_query, "retry_count": retry_count}


def fallback_router(state: GraphState) -> dict[str, Any]:
    """Guardrail node: routes IT to web_search and HR/Finance/Legal directly to create_ticket."""
    return {}


def tavily_search(query: str, max_results: int = 3) -> list[dict]:
    """Call Tavily Search API (restricted strictly to IT fallback)."""
    api_key = settings.tavily_api_key
    if not api_key:
        logger.warning("TAVILY_API_KEY not set; skipping web search")
        return []

    response = httpx.post(
        "https://api.tavily.com/search",
        json={
            "api_key": api_key,
            "query": query,
            "max_results": max_results,
            "search_depth": "basic",
        },
        timeout=15.0,
    )
    response.raise_for_status()
    data = response.json()
    results = []
    for item in data.get("results", [])[:max_results]:
        results.append(
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
            }
        )
    return results


def web_search(state: GraphState) -> dict[str, Any]:
    """Run Tavily web search (IT department only)."""
    department = state.get("department") or "it"
    if department != "it":
        return {"web_results": []}

    query = state.get("user_query") or ""
    try:
        results = tavily_search(query=query, max_results=3)
    except Exception as e:
        logger.error("Tavily search failed: %s", e)
        results = []
    return {"web_results": results}


def grade_web_results(state: GraphState) -> dict[str, Any]:
    """Grade Tavily web results in a single batch call using GRADER_MODEL."""
    web_results = state.get("web_results") or []
    query = state.get("user_query") or ""

    if not web_results:
        return {"web_is_relevant": False, "citations": []}

    chunks = [
        f"Title: {r.get('title', '')}\nURL: {r.get('url', '')}\nContent: {r.get('content', '')}"
        for r in web_results
    ]
    try:
        result = _get_client().grade_chunks(chunks_text=chunks, question=query)
        raw_indices = result.get("relevant_indices", [])
        relevant = [i for i in raw_indices if isinstance(i, int) and 0 <= i < len(web_results)]
        is_relevant = bool(result.get("is_sufficient", False)) and len(relevant) > 0
        citations = [web_results[i]["url"] for i in relevant if web_results[i].get("url")]
        return {"web_is_relevant": is_relevant, "citations": citations}
    except Exception as e:
        logger.error("grade_web_results failed: %s", e)
        return {"web_is_relevant": False, "citations": []}


def generate_answer(state: GraphState) -> dict[str, Any]:
    """Generate a concise grounded answer with inline citations using SMART_MODEL."""
    docs = state.get("retrieved_docs") or []
    relevant_indices = state.get("relevant_indices") or []
    web_results = state.get("web_results") or []
    query = state.get("original_query") or state.get("user_query") or ""

    context_parts: list[str] = []
    citations: list[str] = []

    if relevant_indices and docs:
        for idx in relevant_indices:
            if 0 <= idx < len(docs):
                doc = docs[idx]
                src = doc.get("source_file", "unknown.pdf")
                page = doc.get("page_number", 1)
                cite = f"Source: {src} (Page {page})"
                citations.append(cite)
                context_parts.append(f"[{cite}]\n{doc.get('chunk_text', '')}")
    elif web_results:
        for item in web_results:
            url = item.get("url", "")
            if url:
                citations.append(url)
            context_parts.append(f"[Web: {url}]\n{item.get('content', '')}")

    if not context_parts:
        return {
            "answer": "I could not find enough grounded information to answer your question.",
            "citations": [],
        }

    context = "\n\n".join(context_parts)
    try:
        answer = _get_client().generate_answer(context=context, question=query)
    except Exception as e:
        logger.error("generate_answer failed: %s", e)
        answer = "I encountered an error while generating your answer. Please try again or contact support."

    # Deduplicate citations while preserving order
    unique_citations = list(dict.fromkeys(citations))
    return {"answer": answer, "citations": unique_citations}


def create_ticket(state: GraphState) -> dict[str, Any]:
    """Summarize unresolved issue and create a support ticket in SQLite."""
    department = state.get("department") or "it"
    if department not in ALLOWED_DEPARTMENTS:
        department = "it"
    user_query = state.get("original_query") or state.get("user_query") or ""

    summary_prompt = (
        "Summarize this support request in one concise sentence for a support ticket. "
        "Return only the sentence."
    )
    try:
        summary = _get_client().chat_router(system_prompt=summary_prompt, user_prompt=user_query)
    except Exception:
        summary = user_query[:200] or "Unresolved support request"

    suffix = uuid.uuid4().hex[:4].upper()
    ticket_id = f"TKT-{department.upper()}-{suffix}"

    try:
        crud_create_ticket(
            ticket_id=ticket_id,
            department=department,
            user_query=user_query,
            summary=summary,
        )
    except Exception as e:
        logger.error("Failed to persist ticket %s: %s", ticket_id, e)
        return {
            "ticket_id": None,
            "answer": "I could not find an answer in the knowledge base and failed to create a support ticket.",
        }

    answer = (
        f"I couldn't find a complete answer in our {department.upper()} knowledge base, "
        f"so I've opened a support ticket for you: **{ticket_id}**.\n\n"
        f"**Summary:** {summary}"
    )
    return {"ticket_id": ticket_id, "answer": answer, "citations": []}
