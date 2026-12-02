"""Offline unit tests for the admin API (FastAPI TestClient, patched vector store)."""
from unittest.mock import patch, MagicMock

import pytest
from fastapi.testclient import TestClient
from fastapi import Form

from app.main import app

client = TestClient(app)


# --- Reset DB between tests ---
def _reset_db():
    """Reset the database between tests."""
    from app.db.database import Base, engine, SessionLocal
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


# --- Override get_db per test using app.dependency_overrides ---
# Each test gets an isolated SQLite session via a fresh per-test setup.

@pytest.fixture(autouse=True)
def override_get_db():
    """Override get_db per test with an isolated SQLite session."""
    from app.db.database import get_db, SessionLocal, engine, Base

    # Reset the DB schema for this test
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    def get_db_override():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = get_db_override
    yield
    # Clear override after test
    del app.dependency_overrides[get_db]


# --- Upload tests ---


def test_upload_success():
    """Upload a valid PDF returns 201 with doc info."""
    _reset_db()
    # Seed the document in DB so the query-after-ingest finds it
    from app.db.models import Document as DocModel
    from app.db.database import SessionLocal as SL
    session = SL()
    try:
        doc = DocModel(filename="test.pdf", department="it", chunk_count=5)
        session.add(doc)
        session.commit()
    finally:
        session.close()
    pdf_bytes = b"%PDF-1.4\n%Mock PDF content\n%%EOF"
    with patch("app.api.admin.ingest_pdf") as mock_ingest:
        mock_ingest.return_value = 5
        response = client.post(
            "/api/admin/upload",
            files={"file": ("test.pdf", pdf_bytes, "application/pdf")},
            data={"department": "it"},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["filename"] == "test.pdf"
    assert data["department"] == "it"
    assert data["chunk_count"] == 5


def test_upload_non_pdf_400():
    """Non-.pdf filename returns 400."""
    _reset_db()
    pdf_bytes = b"%PDF-1.4%%EOF"
    response = client.post(
        "/api/admin/upload",
        files={"file": ("test.txt", pdf_bytes, "text/plain")},
        data={"department": "it"},
    )
    assert response.status_code == 400


def test_upload_bad_department_422():
    """Invalid department returns 422."""
    _reset_db()
    pdf_bytes = b"%PDF-1.4%%EOF"
    response = client.post(
        "/api/admin/upload",
        files={"file": ("test.pdf", pdf_bytes, "application/pdf")},
        data={"department": "marketing"},
    )
    assert response.status_code == 422


# --- List docs tests ---


def test_list_docs():
    """List docs returns existing Document rows."""
    _reset_db()
    # Seed a document directly in SQLite
    from app.db.models import Document as DocModel
    from app.db.database import SessionLocal as SL

    session = SL()
    try:
        doc = DocModel(filename="existing.pdf", department="it", chunk_count=3)
        session.add(doc)
        session.commit()
    finally:
        session.close()

    response = client.get("/api/admin/docs")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1


# --- Delete doc tests ---


def test_delete_success():
    """Delete a document: Pinecone purge then SQLite delete."""
    _reset_db()
    from app.db.models import Document as DocModel
    from app.db.database import SessionLocal as SL
    from app.services.vector_store import delete_by_prefix

    session = SL()
    try:
        doc = DocModel(filename="todelete.pdf", department="it", chunk_count=2)
        session.add(doc)
        session.commit()
        doc_id = doc.id
    finally:
        session.close()

    with patch("app.api.admin.delete_by_prefix") as mock_delete:
        response = client.delete(f"/api/admin/docs/{doc_id}")
    assert response.status_code == 200
    # Verify delete_by_prefix was called with correct prefix and department
    # sanitize_filename("todelete.pdf") -> "todelete_pdf", so prefix is "todelete_pdf#"
    mock_delete.assert_called_once_with(f"{'todelete_pdf'}#", "it")


def test_delete_404():
    """Delete a non-existent doc returns 404."""
    _reset_db()
    response = client.delete("/api/admin/docs/9999")
    assert response.status_code == 404
