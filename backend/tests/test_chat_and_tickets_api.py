"""Tests for /api/chat, /api/tickets, and unmocked DB path in ingest_pdf."""

import io
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.db.crud import create_document, create_ticket
from app.db.database import Base, SessionLocal, engine
from app.main import app
from app.services.ingestion import ingest_pdf

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def test_chat_stream_sse():
    mock_client = MagicMock()
    mock_client._strip_thinking_tags.side_effect = lambda s: s
    mock_client.chat_router.return_value = (
        '{"needs_clarification": false, "clarification_question": "", "department": "it"}'
    )
    mock_client.grade_chunks.return_value = {"relevant_indices": [0], "is_sufficient": True}
    mock_client.generate_answer.return_value = "Reset via Okta. Source: it_guide.pdf (Page 1)"

    docs = [
        {
            "source_file": "it_guide.pdf",
            "page_number": 1,
            "department": "it",
            "chunk_text": "Password resets are handled through Okta.",
            "score": 0.9,
        }
    ]

    with (
        patch("app.graph.nodes._get_client", return_value=mock_client),
        patch("app.graph.nodes.query_namespace", return_value=docs),
    ):
        resp = client.post(
            "/api/chat/stream",
            json={"query": "How do I reset my Okta password?", "thread_id": "sse-1"},
        )

    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]
    assert "event: step" in resp.text
    assert "event: done" in resp.text
    assert "Reset via Okta" in resp.text


def test_chat_feedback():
    resp = client.post(
        "/api/chat/feedback",
        json={
            "thread_id": "sse-1",
            "user_query": "How do I reset my password?",
            "department": "it",
            "rating": "up",
            "comment": "Very helpful!",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "recorded"
    assert isinstance(data["feedback_id"], int)


def test_tickets_list_and_resolve():
    create_ticket("TKT-HR-1001", "hr", "Leave balance?", "User asks about leave balance.")
    create_ticket("TKT-IT-1002", "it", "Printer broken", "User reports printer issue.")

    resp = client.get("/api/tickets", params={"department": "hr", "status": "OPEN"})
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["ticket_id"] == "TKT-HR-1001"

    resolve_resp = client.post(
        "/api/tickets/TKT-HR-1001/resolve",
        json={"resolution_note": "Provided PTO policy link"},
    )
    assert resolve_resp.status_code == 200
    resolved_body = resolve_resp.json()
    assert resolved_body["status"] == "CLOSED"
    assert resolved_body["resolved_at"] is not None
    assert resolved_body["resolution_note"] == "Provided PTO policy link"

    missing_resp = client.post("/api/tickets/TKT-NONE-9999/resolve")
    assert missing_resp.status_code == 404


def test_admin_login_and_stats():
    bad_resp = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad_resp.status_code == 401

    ok_resp = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert ok_resp.status_code == 200
    assert ok_resp.json()["authenticated"] is True

    create_document("it_kb.pdf", "it", chunk_count=6)
    create_document("hr_kb.pdf", "hr", chunk_count=4)
    stats_resp = client.get("/api/admin/stats")
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total_documents"] == 2
    assert stats["total_chunks"] == 10
    assert stats["by_department"]["it"] == {"documents": 1, "chunks": 6}
    assert stats["by_department"]["hr"] == {"documents": 1, "chunks": 4}
    assert stats["last_uploaded_at"] is not None


def test_ingest_pdf_persists_document_row():
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    buf = io.BytesIO()
    writer.write(buf)

    db = SessionLocal()
    try:
        with (
            patch("app.services.ingestion.extract_pages", return_value=[(1, "VPN setup instructions.")]),
            patch("app.services.vector_store.embed_texts", return_value=[[0.1] * 384]),
            patch("app.services.vector_store.delete_by_prefix", return_value=0),
            patch("app.services.vector_store.upsert_chunks", return_value=1),
        ):
            count = ingest_pdf(buf.getvalue(), "vpn.pdf", "it", db)
        assert count == 1
    finally:
        db.close()
