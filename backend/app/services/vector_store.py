"""Vector store operations with Pinecone Serverless and fastembed (lazy singletons)."""

from typing import List

from app.config import settings

ALLOWED_DEPARTMENTS = {"it", "hr", "finance", "legal"}

_embedding_model = None
_pinecone_index = None


def _get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        from fastembed import TextEmbedding

        _embedding_model = TextEmbedding(model_name=settings.embedding_model)
    return _embedding_model


def _get_pinecone_index():
    global _pinecone_index
    if _pinecone_index is None:
        if not settings.pinecone_api_key:
            raise RuntimeError("PINECONE_API_KEY is not configured")
        from pinecone import Pinecone

        pc = Pinecone(api_key=settings.pinecone_api_key)
        _pinecone_index = pc.Index(settings.pinecone_index_name)
    return _pinecone_index


def _validate_department(department: str) -> None:
    if department not in ALLOWED_DEPARTMENTS:
        raise ValueError(f"Invalid department: {department}")


def embed_texts(texts: List[str]) -> List[List[float]]:
    """Embed a list of strings using fastembed ONNX (384 dimensions)."""
    if not texts:
        return []
    model = _get_embedding_model()
    return [vec.tolist() for vec in model.embed(texts)]


def delete_by_prefix(prefix: str, department: str) -> int:
    """Delete all vectors in *department* namespace whose ID starts with *prefix*."""
    _validate_department(department)
    idx = _get_pinecone_index()

    ids: List[str] = []
    try:
        for page in idx.list(prefix=prefix, namespace=department):
            if isinstance(page, str):
                ids.append(page)
            elif isinstance(page, (list, tuple)):
                ids.extend(str(item) for item in page)
    except Exception:
        return 0

    if not ids:
        return 0

    deleted = 0
    batch_size = 1000
    for i in range(0, len(ids), batch_size):
        batch = ids[i : i + batch_size]
        idx.delete(ids=batch, namespace=department)
        deleted += len(batch)
    return deleted


def upsert_chunks(vectors: List[dict], department: str) -> int:
    """Upsert vector dicts into the Pinecone *department* namespace."""
    _validate_department(department)
    if not vectors:
        return 0
    idx = _get_pinecone_index()

    total = 0
    batch_size = 100
    for i in range(0, len(vectors), batch_size):
        batch = vectors[i : i + batch_size]
        idx.upsert(vectors=batch, namespace=department)
        total += len(batch)
    return total


def query_namespace(query_text: str, department: str, top_k: int = 4) -> List[dict]:
    """Search Pinecone inside a single department namespace (top_k=4)."""
    _validate_department(department)
    query_vector = embed_texts([query_text])[0]
    idx = _get_pinecone_index()

    response = idx.query(
        vector=query_vector,
        top_k=top_k,
        namespace=department,
        include_metadata=True,
    )
    matches = getattr(response, "matches", None) or response.get("matches", [])
    results: List[dict] = []
    for match in matches:
        meta = getattr(match, "metadata", None) or match.get("metadata", {}) or {}
        score = getattr(match, "score", None)
        if score is None and isinstance(match, dict):
            score = match.get("score", 0.0)
        results.append(
            {
                "source_file": meta.get("source_file", "unknown.pdf"),
                "page_number": meta.get("page_number", 1),
                "department": meta.get("department", department),
                "chunk_text": meta.get("text", ""),
                "score": float(score or 0.0),
            }
        )
    return results
