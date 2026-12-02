"""PDF ingestion: extract pages, chunk text, sanitize filenames."""
import io
from typing import List

import pypdf


# --- Extract pages from PDF bytes ---

def extract_pages(pdf_bytes: bytes) -> list[tuple[int, str]]:
    """Extract text from each page of a PDF.

    Returns a list of (page_number, text) tuples, 1-indexed.
    Blank-pages (no extractable text) are skipped.
    Raises ValueError if zero extractable text overall.
    """
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    pages: list[tuple[int, str]] = []
    total_text = 0
    for i, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        stripped = text.strip()
        if stripped:
            pages.append((i, stripped))
            total_text += len(stripped)
    if not total_text:
        raise ValueError(
            "PDF has no extractable text; scanned PDFs are not supported"
        )
    return pages


# --- Chunk text ---

def chunk_text(text: str, chunk_size: int = 1200, chunk_overlap: int = 150) -> list[str]:
    """Split text into overlapping chunks.

    chunk_size: target chars per chunk.
    chunk_overlap: chars to overlap between adjacent chunks.
    """
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start += chunk_size - chunk_overlap
    return chunks


# --- Sanitize filename ---

def sanitize_filename(name: str) -> str:
    """Lowercase, replace anything outside [a-z0-9_-] with underscore.

    Ensures the result does not contain '#'.
    """
    # Lowercase
    name = name.lower()
    # Replace anything not a-z, 0-9, _, - with _
    import re
    name = re.sub(r"[^a-z0-9_-]", "_", name)
    # Ensure no '#' characters
    name = name.replace("#", "_")
    return name


# --- Ingest PDF ---

def ingest_pdf(pdf_bytes: bytes, filename: str, department: str, db_session) -> int:
    """Full ingest pipeline: extract, chunk, embed, upsert to Pinecone, upsert SQLite record.

    Returns the chunk count.
    Raises ValueError on failure; if step 3 (embed) or step 5 (SQLite) fails,
    the SQLite record is NOT written as successful.
    """
    # 1. Validate department
    if department not in {"it", "hr", "finance", "legal"}:
        raise ValueError(f"Invalid department: {department}")

    # 2. Extract pages and chunk
    pages = extract_pages(pdf_bytes)
    if not pages:
        raise ValueError("PDF has no extractable text")

    # Collect all chunked text with page/filename metadata
    all_chunks: list[str] = []
    page_nums: list[int] = []
    source_files: list[str] = []
    for page_num, page_text in pages:
        chunks = chunk_text(page_text)
        for chunk in chunks:
            all_chunks.append(chunk)
            page_nums.append(page_num)
            source_files.append(filename)

    if not all_chunks:
        raise ValueError("PDF produced zero chunks after chunking")

    # 3. Embed all chunks
    from app.services.vector_store import embed_texts
    vectors_emb = embed_texts(all_chunks)

    # 4. Build vector dicts and sanitize filename
    from app.services.vector_store import ALLOWED_DEPARTMENTS, delete_by_prefix, upsert_chunks as upsert_vectors
    sanitized = sanitize_filename(filename)

    # Vector IDs: {sanitized}#p{page}_c{chunk_index}
    vectors: list[dict] = []
    for i, (chunk, page_num, source_file) in enumerate(zip(all_chunks, page_nums, source_files)):
        chunk_index = i + 1  # 1-based chunk index per PDF
        vector_id = f"{sanitized}#p{page_num}_c{chunk_index}"
        vectors.append({
            "id": vector_id,
            "values": vectors_emb[i],
            "metadata": {
                "source_file": source_file,
                "page_number": page_num,
                "department": department,
                "text": chunk,
            },
        })

    # 5. Purge existing vectors with prefix {sanitized}# in that namespace
    delete_count = delete_by_prefix(f"{sanitized}#", department)

    # 6. Upsert new vectors
    upserted = upsert_vectors(vectors, department)

    # 7. Upsert SQLite Document record (create or update by filename + department)
    from datetime import datetime, timezone
    from app.db.models import Document as DocModel
    try:
        now = datetime.now(timezone.utc)
        doc = db_session.query(DocModel).filter(
            DocModel.filename == filename,
            DocModel.department == department,
        ).first()
        if doc is None:
            doc = DocModel(
                filename=filename,
                department=department,
                chunk_count=upserted,
                uploaded_at=now,
            )
            db_session.add(doc)
        else:
            doc.chunk_count = upserted
            doc.uploaded_at = now
        db_session.commit()
    except Exception:
        # If step 5 (SQLite commit) fails, do not write the record as successful
        db_session.rollback()
        raise

    return upserted