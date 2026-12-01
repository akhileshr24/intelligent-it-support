"""Tests for Phase 1 CRUD operations (all mocked)."""
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone

from app.db.database import engine, Base, Document, Ticket, Feedback, SessionLocal
from app.db.crud import (
    create_document,
    get_documents,
    delete_document,
    delete_document_by_id,
    create_ticket,
    get_tickets,
    create_feedback,
)


def _reset_db():
    """Reset the database between tests."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


# --- Document tests ---

def test_create_document():
    """Test creating a document registry entry."""
    _reset_db()
    doc = create_document(filename="test.pdf", department="it", chunk_count=3)
    assert doc.filename == "test.pdf"
    assert doc.department == "it"
    assert doc.chunk_count == 3


def test_get_documents():
    """Test getting all documents."""
    _reset_db()
    create_document(filename="doc1.pdf", department="it", chunk_count=1)
    create_document(filename="doc2.pdf", department="hr", chunk_count=2)
    docs = get_documents()
    assert len(docs) == 2


def test_delete_document_by_filename_and_department():
    """Test deleting a document by filename and department."""
    _reset_db()
    create_document(filename="test.pdf", department="it", chunk_count=1)
    result = delete_document(filename="test.pdf", department="it")
    assert result == True
    docs = get_documents()
    assert len(docs) == 0


def test_delete_document_by_id():
    """Test deleting a document by integer ID."""
    _reset_db()
    doc = create_document(filename="test.pdf", department="it", chunk_count=1)
    result = delete_document_by_id(doc.id)
    assert result == True
    # Verify document is gone by creating a new session
    session = SessionLocal()
    try:
        remaining = session.query(Document).get(doc.id)
        assert remaining is None
    finally:
        session.close()


def test_delete_document_by_id_not_found():
    """Test deleting a document by ID that doesn't exist."""
    from app.db.crud import delete_document_by_id
    _reset_db()
    result = delete_document_by_id(9999)
    assert result == False


# --- Ticket tests ---

def test_create_ticket():
    """Test creating a ticket."""
    _reset_db()
    ticket = create_ticket(
        ticket_id="TKT-TEST-001",
        department="it",
        user_query="test query",
        summary="test summary",
    )
    assert ticket.ticket_id == "TKT-TEST-001"
    assert ticket.department == "it"
    assert ticket.status == "OPEN"


def test_get_tickets():
    """Test getting tickets."""
    _reset_db()
    create_ticket(ticket_id="TKT-TEST-001", department="it", user_query="q", summary="s")
    tickets = get_tickets()
    assert len(tickets) == 1
    assert tickets[0].ticket_id == "TKT-TEST-001"


def test_get_tickets_filter():
    """Test getting tickets filtered by department."""
    _reset_db()
    create_ticket(ticket_id="TKT-TEST-001", department="it", user_query="q", summary="s")
    tickets = get_tickets(department="it")
    assert len(tickets) == 1


# --- Feedback tests ---

def test_create_feedback():
    """Test creating feedback."""
    _reset_db()
    feedback = create_feedback(
        thread_id="thread-1",
        user_query="test query",
        department="it",
        rating="up",
        comment="test comment",
    )
    assert feedback.thread_id == "thread-1"
    assert feedback.rating == "up"
    assert feedback.comment == "test comment"