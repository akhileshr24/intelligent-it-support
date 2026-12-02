"""State schema for the LangGraph Multi-Department Agentic RAG workflow."""

from typing import TypedDict


class GraphState(TypedDict, total=False):
    """TypedDict state passed between LangGraph nodes."""

    # Input & turn tracking
    user_query: str
    original_query: str
    thread_id: str
    previous_query: str

    # Routing & clarification
    needs_clarification: bool
    clarification_question: str
    department: str  # "it" | "hr" | "finance" | "legal"

    # Retrieval & grading
    retry_count: int
    retrieved_docs: list[dict]
    relevant_indices: list[int]
    is_sufficient: bool

    # IT-only web fallback
    web_results: list[dict]
    web_is_relevant: bool

    # Final outputs
    citations: list[str]
    answer: str
    ticket_id: str | None


def build_turn_input(
    user_query: str,
    thread_id: str,
    previous_state: dict | None = None,
) -> GraphState:
    """Reset per-turn fields and merge clarification reply if previous turn paused."""
    merged_query = user_query.strip()
    if previous_state and previous_state.get("needs_clarification"):
        prev = (previous_state.get("previous_query") or previous_state.get("user_query") or "").strip()
        if prev:
            merged_query = f"{prev} — {merged_query}"

    return GraphState(
        user_query=merged_query,
        original_query=merged_query,
        thread_id=thread_id,
        previous_query="",
        needs_clarification=False,
        clarification_question="",
        department="",
        retry_count=0,
        retrieved_docs=[],
        relevant_indices=[],
        is_sufficient=False,
        web_results=[],
        web_is_relevant=False,
        citations=[],
        answer="",
        ticket_id=None,
    )
