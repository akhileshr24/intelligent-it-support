"""Support tickets API endpoints with real-time resolution timestamps."""

from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status as http_status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Ticket

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


class ResolveTicketRequest(BaseModel):
    resolution_note: str | None = None


@router.get("")
def list_tickets(
    department: str | None = None,
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """List support tickets with optional department and status filters."""
    query = db.query(Ticket)
    if department:
        query = query.filter(Ticket.department == department)
    if status:
        query = query.filter(Ticket.status == status)

    tickets = query.order_by(Ticket.created_at.desc()).all()
    return [
        {
            "id": t.id,
            "ticket_id": t.ticket_id,
            "department": t.department,
            "user_query": t.user_query,
            "summary": t.summary,
            "status": t.status,
            "created_at": t.created_at,
            "resolved_at": t.resolved_at,
            "resolution_note": t.resolution_note,
        }
        for t in tickets
    ]


@router.post("/{ticket_id}/resolve")
@router.post("/{ticket_id}")
def resolve_ticket(
    ticket_id: str,
    payload: ResolveTicketRequest | None = Body(default=None),
    db: Session = Depends(get_db),
):
    """Mark a support ticket as CLOSED with a real UTC resolved_at timestamp."""
    ticket = db.query(Ticket).filter(Ticket.ticket_id == ticket_id).first()
    if ticket is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    ticket.status = "CLOSED"
    ticket.resolved_at = datetime.now(timezone.utc)
    if payload and payload.resolution_note:
        ticket.resolution_note = payload.resolution_note.strip()
    db.commit()
    db.refresh(ticket)

    return {
        "ticket_id": ticket.ticket_id,
        "status": ticket.status,
        "resolved_at": ticket.resolved_at,
        "resolution_note": ticket.resolution_note,
    }
