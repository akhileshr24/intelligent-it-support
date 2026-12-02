"""Mocked tests for the LangGraph Multi-Department Agentic RAG workflow."""

from unittest.mock import MagicMock, patch

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.db.database import Base, SessionLocal, engine
from app.db.models import Ticket
from app.graph.state import build_turn_input
from app.graph.workflow import build_workflow


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def test_clarification_pause_and_merge():
    workflow = build_workflow(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "t-clarify"}}

    mock_client = MagicMock()
    mock_client._strip_thinking_tags.side_effect = lambda s: s
    mock_client.chat_router.return_value = (
        '{"needs_clarification": true, "clarification_question": "What error do you see?", "department": ""}'
    )

    with patch("app.graph.nodes._get_client", return_value=mock_client):
        turn1 = build_turn_input("My laptop isn't working", "t-clarify")
        res1 = workflow.invoke(turn1, config=config)

    assert res1["needs_clarification"] is True
    assert "What error do you see?" in res1["answer"]

    # Second turn merges previous vague query with follow-up
    snapshot = workflow.get_state(config)
    turn2 = build_turn_input("Wi-Fi disconnects every 5 minutes", "t-clarify", snapshot.values)
    assert "My laptop isn't working" in turn2["user_query"]
    assert "Wi-Fi disconnects every 5 minutes" in turn2["user_query"]


def test_happy_path_kb_answer():
    workflow = build_workflow(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "t-happy"}}

    mock_client = MagicMock()
    mock_client._strip_thinking_tags.side_effect = lambda s: s
    mock_client.chat_router.return_value = (
        '{"needs_clarification": false, "clarification_question": "", "department": "hr"}'
    )
    mock_client.grade_chunks.return_value = {"relevant_indices": [0], "is_sufficient": True}
    mock_client.generate_answer.return_value = "You get 20 days of PTO. Source: hr_policy.pdf (Page 3)"

    sample_docs = [
        {
            "source_file": "hr_policy.pdf",
            "page_number": 3,
            "department": "hr",
            "chunk_text": "Employees receive 20 days of paid time off annually.",
            "score": 0.92,
        }
    ]

    with (
        patch("app.graph.nodes._get_client", return_value=mock_client),
        patch("app.graph.nodes.query_namespace", return_value=sample_docs),
    ):
        res = workflow.invoke(build_turn_input("How many PTO days do we get?", "t-happy"), config=config)

    assert res["department"] == "hr"
    assert "20 days of PTO" in res["answer"]
    assert "Source: hr_policy.pdf (Page 3)" in res["citations"]
    assert res["ticket_id"] is None


def test_hr_blocks_web_search_and_creates_ticket():
    workflow = build_workflow(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "t-hr-ticket"}}

    mock_client = MagicMock()
    mock_client._strip_thinking_tags.side_effect = lambda s: s
    mock_client.chat_router.side_effect = [
        '{"needs_clarification": false, "clarification_question": "", "department": "hr"}',
        "Employee asks about sabbatical eligibility",
        "Employee asks about sabbatical eligibility",
        "Employee asks about sabbatical eligibility.",
    ]
    mock_client.grade_chunks.return_value = {"relevant_indices": [], "is_sufficient": False}

    with (
        patch("app.graph.nodes._get_client", return_value=mock_client),
        patch("app.graph.nodes.query_namespace", return_value=[]),
        patch("app.graph.nodes.tavily_search") as mock_tavily,
    ):
        res = workflow.invoke(build_turn_input("What is the sabbatical policy?", "t-hr-ticket"), config=config)

    mock_tavily.assert_not_called()
    assert res["ticket_id"] is not None
    assert res["ticket_id"].startswith("TKT-HR-")

    db = SessionLocal()
    try:
        ticket = db.query(Ticket).filter(Ticket.ticket_id == res["ticket_id"]).first()
        assert ticket is not None
        assert ticket.status == "OPEN"
    finally:
        db.close()


def test_it_uses_tavily_fallback_when_kb_insufficient():
    workflow = build_workflow(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "t-it-web"}}

    mock_client = MagicMock()
    mock_client._strip_thinking_tags.side_effect = lambda s: s
    mock_client.chat_router.side_effect = [
        '{"needs_clarification": false, "clarification_question": "", "department": "it"}',
        "VPN error 619 troubleshooting",
        "VPN error 619 fix Windows",
    ]
    # query_namespace returns [] so KB grading short-circuits; grade_chunks is called once for web_results
    mock_client.grade_chunks.return_value = {"relevant_indices": [0], "is_sufficient": True}
    mock_client.generate_answer.return_value = "Restart the WAN Miniport driver. https://support.example.com/vpn-619"

    web_hits = [
        {
            "title": "Fix VPN Error 619",
            "url": "https://support.example.com/vpn-619",
            "content": "Restart the WAN Miniport (PPTP) driver in Device Manager.",
        }
    ]

    with (
        patch("app.graph.nodes._get_client", return_value=mock_client),
        patch("app.graph.nodes.query_namespace", return_value=[]),
        patch("app.graph.nodes.tavily_search", return_value=web_hits) as mock_tavily,
    ):
        res = workflow.invoke(build_turn_input("How do I fix VPN error 619?", "t-it-web"), config=config)

    mock_tavily.assert_called_once()
    assert res["ticket_id"] is None
    assert "https://support.example.com/vpn-619" in res["citations"]
    assert "WAN Miniport" in res["answer"]
