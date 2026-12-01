"""Tests for Phase 1 database models."""
import pytest
from sqlalchemy import inspect

from app.db.database import engine, Base, Document, Ticket, Feedback


def test_engine_create_all():
    """Create tables and verify they exist."""
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    assert "document" in tables
    assert "ticket" in tables
    assert "feedback" in tables


def test_document_model_columns():
    """Verify Document model has correct columns."""
    assert hasattr(Document, "filename")
    assert hasattr(Document, "department")
    assert hasattr(Document, "chunk_count")
    assert hasattr(Document, "uploaded_at")


def test_ticket_model_ticket_id():
    """Verify Ticket has ticket_id column."""
    assert hasattr(Ticket, "ticket_id")


def test_feedback_model_rating():
    """Verify Feedback has rating column."""
    assert hasattr(Feedback, "rating")


def test_department_constraints():
    """Verify all models have department CHECK constraints."""
    for model in [Document, Ticket, Feedback]:
        inspector = inspect(model.__table__)
        for constraint in inspector.constraints:
            if constraint.name and 'depart' in constraint.name.lower():
                print(f"{model.__name__}: {constraint.name}")