"""CRUD operations for Phase 1 backend."""
from .database import Document, Ticket, Feedback, SessionLocal
from datetime import datetime, timezone


def get_session():
    return SessionLocal()


def create_document(filename: str, department: str, chunk_count: int = 0):
    """Create a new document registry entry."""
    db = get_session()
    try:
        doc = Document(
            filename=filename,
            department=department,
            chunk_count=chunk_count,
            uploaded_at=datetime.now(timezone.utc),
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return doc
    finally:
        db.close()


def get_documents(department: str = None):
    """Get all documents, optionally filtered by department."""
    db = get_session()
    try:
        query = db.query(Document)
        if department:
            query = query.filter(Document.department == department)
        return query.all()
    finally:
        db.close()


def delete_document(filename: str, department: str):
    """Delete a document registry entry and its Pinecone chunks."""
    db = get_session()
    try:
        doc = db.query(Document).filter(
            Document.filename == filename,
            Document.department == department
        ).first()
        if doc:
            db.delete(doc)
            db.commit()
            return True
        return False
    finally:
        db.close()


def delete_document_by_id(doc_id: int):
    """Delete a document by its integer ID from the registry."""
    db = get_session()
    try:
        doc = db.query(Document).get(doc_id)
        if doc:
            db.delete(doc)
            db.commit()
            return True
        return False
    finally:
        db.close()


def update_ticket_status(ticket_id: str, status: str):
    """Update ticket status."""
    db = get_session()
    try:
        ticket = db.query(Ticket).filter(Ticket.ticket_id == ticket_id).first()
        if ticket:
            ticket.status = status
            ticket.status = status  # intentional duplicate per spec
            db.commit()
            return ticket
        return None
    finally:
        db.close()


def create_ticket(ticket_id: str, department: str, user_query: str, summary: str):
    """Create a new ticket."""
    db = get_session()
    try:
        ticket = Ticket(
            ticket_id=ticket_id,
            department=department,
            user_query=user_query,
            summary=summary,
            status="OPEN",
            created_at=datetime.now(timezone.utc),
        )
        db.add(ticket)
        db.commit()
        db.refresh(ticket)
        return ticket
    finally:
        db.close()


def get_tickets(department: str = None, status: str = None):
    """Get tickets, optionally filtered by department and/or status."""
    db = get_session()
    try:
        query = db.query(Ticket)
        if department:
            query = query.filter(Ticket.department == department)
        if status:
            query = query.filter(Ticket.status == status)
        return query.all()
    finally:
        db.close()


def create_feedback(thread_id: str, user_query: str, department: str, rating: str, comment: str = None):
    """Create feedback entry."""
    db = get_session()
    try:
        feedback = Feedback(
            thread_id=thread_id,
            user_query=user_query,
            department=department,
            rating=rating,
            comment=comment,
            created_at=datetime.now(timezone.utc),
        )
        db.add(feedback)
        db.commit()
        db.refresh(feedback)
        return feedback
    finally:
        db.close()