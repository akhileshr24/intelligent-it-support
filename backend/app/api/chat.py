"""Chat streaming (SSE) and feedback endpoints."""

import json
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Feedback
from app.graph.state import build_turn_input
from app.graph.workflow import compiled_workflow
from app.services.vector_store import ALLOWED_DEPARTMENTS

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1)
    thread_id: str | None = None


class FeedbackRequest(BaseModel):
    thread_id: str = Field(..., min_length=1)
    user_query: str = Field(..., min_length=1)
    department: str
    rating: Literal["up", "down"]
    comment: str | None = None


def _sse_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/stream")
def chat_stream(payload: ChatRequest):
    """Stream live LangGraph node steps and final answer via Server-Sent Events."""
    thread_id = payload.thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    # Check if previous turn paused for clarification
    previous_state = None
    try:
        snapshot = compiled_workflow.get_state(config)
        if snapshot and snapshot.values:
            previous_state = snapshot.values
    except Exception:
        previous_state = None

    turn_input = build_turn_input(
        user_query=payload.query,
        thread_id=thread_id,
        previous_state=previous_state,
    )

    def event_generator():
        final_state: dict = dict(turn_input)
        try:
            for update in compiled_workflow.stream(turn_input, config=config, stream_mode="updates"):
                for node_name, node_output in update.items():
                    if isinstance(node_output, dict):
                        final_state.update(node_output)
                    yield _sse_event(
                        "step",
                        {
                            "node": node_name,
                            "department": final_state.get("department", ""),
                            "retry_count": final_state.get("retry_count", 0),
                            "needs_clarification": final_state.get("needs_clarification", False),
                        },
                    )

            yield _sse_event(
                "done",
                {
                    "thread_id": thread_id,
                    "department": final_state.get("department", ""),
                    "needs_clarification": final_state.get("needs_clarification", False),
                    "answer": final_state.get("answer", ""),
                    "citations": final_state.get("citations", []),
                    "ticket_id": final_state.get("ticket_id"),
                },
            )
        except Exception as e:
            yield _sse_event("error", {"detail": str(e)})

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
def submit_feedback(payload: FeedbackRequest, db: Session = Depends(get_db)):
    """Record thumbs-up/down feedback on a chat answer."""
    if payload.department not in ALLOWED_DEPARTMENTS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invalid department. Must be one of {sorted(ALLOWED_DEPARTMENTS)}",
        )

    feedback = Feedback(
        thread_id=payload.thread_id,
        user_query=payload.user_query,
        department=payload.department,
        rating=payload.rating,
        comment=payload.comment,
        created_at=datetime.now(timezone.utc),
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)

    return {"status": "recorded", "feedback_id": feedback.id}
