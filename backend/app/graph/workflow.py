"""LangGraph workflow definition for the Multi-Department Agentic RAG system."""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.graph.nodes import (
    assess_and_route,
    batch_grade_docs,
    create_ticket,
    fallback_router,
    generate_answer,
    grade_web_results,
    retrieve_kb,
    rewrite_query,
    web_search,
)
from app.graph.state import GraphState


def route_after_assess(state: GraphState) -> str:
    """Pause turn if clarification is needed; otherwise proceed to retrieve_kb."""
    if state.get("needs_clarification"):
        return END
    return "retrieve_kb"


def route_after_grade(state: GraphState) -> str:
    """Route based on grading sufficiency and retry budget (max 2 rewrites)."""
    if state.get("is_sufficient"):
        return "generate_answer"
    if int(state.get("retry_count") or 0) >= 2:
        return "fallback_router"
    return "rewrite_query"


def route_after_fallback(state: GraphState) -> str:
    """CRITICAL GUARDRAIL: Tavily web search is strictly IT-only."""
    if state.get("department") == "it":
        return "web_search"
    return "create_ticket"


def route_after_web_grade(state: GraphState) -> str:
    """Use web results if relevant; otherwise escalate to support ticket."""
    if state.get("web_is_relevant"):
        return "generate_answer"
    return "create_ticket"


def build_workflow(checkpointer=None):
    """Build and compile the LangGraph StateGraph."""
    graph = StateGraph(GraphState)

    graph.add_node("assess_and_route", assess_and_route)
    graph.add_node("retrieve_kb", retrieve_kb)
    graph.add_node("batch_grade_docs", batch_grade_docs)
    graph.add_node("rewrite_query", rewrite_query)
    graph.add_node("fallback_router", fallback_router)
    graph.add_node("web_search", web_search)
    graph.add_node("grade_web_results", grade_web_results)
    graph.add_node("generate_answer", generate_answer)
    graph.add_node("create_ticket", create_ticket)

    graph.add_edge(START, "assess_and_route")
    graph.add_conditional_edges(
        "assess_and_route",
        route_after_assess,
        {"retrieve_kb": "retrieve_kb", END: END},
    )
    graph.add_edge("retrieve_kb", "batch_grade_docs")
    graph.add_conditional_edges(
        "batch_grade_docs",
        route_after_grade,
        {
            "generate_answer": "generate_answer",
            "rewrite_query": "rewrite_query",
            "fallback_router": "fallback_router",
        },
    )
    graph.add_edge("rewrite_query", "retrieve_kb")
    graph.add_conditional_edges(
        "fallback_router",
        route_after_fallback,
        {"web_search": "web_search", "create_ticket": "create_ticket"},
    )
    graph.add_edge("web_search", "grade_web_results")
    graph.add_conditional_edges(
        "grade_web_results",
        route_after_web_grade,
        {"generate_answer": "generate_answer", "create_ticket": "create_ticket"},
    )
    graph.add_edge("generate_answer", END)
    graph.add_edge("create_ticket", END)

    return graph.compile(checkpointer=checkpointer or MemorySaver())


# Shared compiled workflow singleton with in-memory checkpointer for thread state
_default_checkpointer = MemorySaver()
compiled_workflow = build_workflow(checkpointer=_default_checkpointer)
