from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.services.embedding_service import generate_embedding


def retrieve_relevant_chunks(
    db: Session,
    organization_id: UUID,
    query: str,
    top_k: int = 5,
    min_similarity: float = 0.30,
) -> list[dict]:

    if not query or not query.strip():
        raise ValueError("Query cannot be empty")

    if top_k < 1:
        raise ValueError("top_k must be at least 1")

    if not 0 <= min_similarity <= 1:
        raise ValueError("min_similarity must be between 0 and 1")

    query_embedding = generate_embedding(query, is_query=True)

    distance = DocumentChunk.embedding.cosine_distance(query_embedding)

    statement = (
        select(
            DocumentChunk,
            Document.filename,
            distance.label("distance"),
        )
        .join(Document, DocumentChunk.document_id == Document.id)
        .where(
            Document.organization_id == organization_id,
            DocumentChunk.embedding.is_not(None),
            Document.status == "completed",
        )
        .order_by(distance.asc())
        .limit(top_k)
    )

    results = db.execute(statement).all()

    relevant_chunks = []

    for chunk, filename, cosine_distance in results:
        similarity = 1 - float(cosine_distance)

        if similarity < min_similarity:
            continue

        relevant_chunks.append(
            {
                "chunk_id": str(chunk.id),
                "document_id": str(chunk.document_id),
                "filename": filename,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "similarity": round(similarity, 4),
            }
        )

    return relevant_chunks
