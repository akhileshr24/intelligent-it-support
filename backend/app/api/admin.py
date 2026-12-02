"""Admin API endpoints for PDF upload, document listing, and deletion."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Document
from app.services.ingestion import ingest_pdf, sanitize_filename
from app.services.vector_store import ALLOWED_DEPARTMENTS, delete_by_prefix

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/upload", status_code=status.HTTP_200_OK)
async def upload_pdf(
    file: UploadFile = File(...),
    department: str = Form(...),
    db: Session = Depends(get_db),
):
    """Upload a PDF file for a department, ingest into Pinecone and SQLite."""
    filename = file.filename or ""

    if department not in ALLOWED_DEPARTMENTS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invalid department. Must be one of {sorted(ALLOWED_DEPARTMENTS)}",
        )

    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are allowed",
        )

    pdf_bytes = await file.read()

    try:
        chunk_count = ingest_pdf(
            pdf_bytes=pdf_bytes,
            filename=filename,
            department=department,
            db_session=db,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))

    doc = (
        db.query(Document)
        .filter(Document.filename == filename, Document.department == department)
        .first()
    )
    if doc is None:
        raise HTTPException(status_code=500, detail="Document record not created")

    return {
        "doc_id": doc.id,
        "filename": filename,
        "department": department,
        "chunk_count": chunk_count,
    }


@router.get("/stats")
def kb_stats(db: Session = Depends(get_db)):
    """Return real-time Knowledge Base statistics from SQLite."""
    rows = db.query(Document).all()
    by_department = {dept: {"documents": 0, "chunks": 0} for dept in sorted(ALLOWED_DEPARTMENTS)}
    total_chunks = 0
    last_uploaded_at = None

    for row in rows:
        total_chunks += row.chunk_count or 0
        if row.department in by_department:
            by_department[row.department]["documents"] += 1
            by_department[row.department]["chunks"] += row.chunk_count or 0
        if row.uploaded_at and (last_uploaded_at is None or row.uploaded_at > last_uploaded_at):
            last_uploaded_at = row.uploaded_at

    return {
        "total_documents": len(rows),
        "total_chunks": total_chunks,
        "last_uploaded_at": last_uploaded_at,
        "by_department": by_department,
    }


@router.get("/docs")
def list_docs(db: Session = Depends(get_db)):
    """List all Document rows from SQLite."""
    rows = db.query(Document).order_by(Document.uploaded_at.desc()).all()
    return [
        {
            "id": r.id,
            "filename": r.filename,
            "department": r.department,
            "chunk_count": r.chunk_count,
            "uploaded_at": r.uploaded_at,
        }
        for r in rows
    ]


@router.delete("/docs/{doc_id}")
def delete_doc(doc_id: int, db: Session = Depends(get_db)):
    """Delete a document: purge Pinecone vectors first, then delete SQLite row."""
    doc = db.get(Document, doc_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    sanitized = sanitize_filename(doc.filename)
    delete_by_prefix(f"{sanitized}#", doc.department)

    db.delete(doc)
    db.commit()
    return {"detail": "Document deleted"}
