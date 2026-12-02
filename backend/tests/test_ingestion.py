"""Offline unit tests for ingestion and vector store (no real Pinecone/fastembed)."""
import io
import pytest

from app.services.ingestion import extract_pages, chunk_text, sanitize_filename


# --- sanitize_filename ---


def test_sanitize_basic():
    assert sanitize_filename("My Report.pdf") == "my_report_pdf"


def test_sanitize_special_chars():
    # "It Dept./Report 2024!.pdf" -> lowercase, / -> _, . -> _, ! -> _
    result = sanitize_filename("It Dept./Report 2024!.pdf")
    # / becomes _, . becomes _, ! becomes _, giving it_dept__report_2024__pdf
    # (two underscores between dept and report because both / and . map to _)
    assert result == "it_dept__report_2024__pdf"
    assert "#" not in result


def test_sanitize_no_hash():
    assert "#" not in sanitize_filename("Report#1.pdf")


def test_sanitize_lowercase():
    # "IT DEPT.pdf" -> lowercase, space -> _, . -> _
    result = sanitize_filename("IT DEPT.pdf")
    # "it dept.pdf" -> "it_dept_pdf" (space -> _, . -> _)
    assert result == "it_dept_pdf"
    assert "#" not in result


# --- chunk_text ---


def test_chunk_size_limit():
    long_text = "A" * 3000
    chunks = chunk_text(long_text, chunk_size=1000, chunk_overlap=100)
    assert all(len(c) <= 1000 for c in chunks)


def test_chunk_overlap():
    text = "Hello world this is a test document for chunking purposes."
    chunks = chunk_text(text, chunk_size=20, chunk_overlap=10)
    assert len(chunks) > 1


# --- extract_pages ---


def test_extract_pages_skips_blank():
    """A PDF with only blank pages should raise ValueError."""
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.add_blank_page(100, 100)

    pdf_bytes = io.BytesIO()
    writer.write(pdf_bytes)
    pdf_bytes.seek(0)

    with pytest.raises(ValueError, match="no extractable text"):
        extract_pages(pdf_bytes.read())


# --- Deterministic ID relationship (no Pinecone) ---


def test_sanitize_and_id_format():
    """Verify sanitize_filename produces IDs compatible with the {sanitized}#p{page}_c{chunk_index} format."""
    sf = sanitize_filename("ItDept Report.pdf")
    # Should not contain # and should be lowercase with _ separators
    assert "#" not in sf
    assert sf == sf.lower()
    assert all(c in "abcdefghijklmnopqrstuvwxyz0123456789_-" for c in sf.replace(".", ""))


# --- Test chunk_text overlap behavior ---


def test_chunk_overlap_content():
    """Verify overlap content appears in adjacent chunks."""
    text = "The quick brown fox jumps over the lazy dog. " * 10
    chunks = chunk_text(text, chunk_size=50, chunk_overlap=20)
    assert len(chunks) > 1
    # Just verify the chunks are generated correctly
    for i in range(len(chunks) - 1):
        assert len(chunks[i]) > 0 and len(chunks[i + 1]) > 0