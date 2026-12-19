import logging

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.services.document_extractor import extract_document_text
from app.rag.chunking import chunk_text
from app.services.embedding_service import generate_embeddings

logger = logging.getLogger(__name__)


def process_document(db: Session, document: Document) -> Document:
    try:
        extracted_text = extract_document_text(document.storage_key)

        chunks = chunk_text(
            extracted_text,
            chunk_size=1000,
            overlap=150,
        )

        if not chunks:
            raise ValueError("No chunks generated from document")

        embeddings = []

        for start in range(0, len(chunks), 100):
            batch = chunks[start : start + 100]
            embeddings.extend(generate_embeddings(batch))

        db.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == document.id)
        )

        for index, (content, embedding) in enumerate(
            zip(chunks, embeddings, strict=True)
        ):
            db.add(
                DocumentChunk(
                    document_id=document.id,
                    chunk_index=index,
                    content=content,
                    char_count=len(content),
                    embedding=embedding,
                )
            )

        return document

    except Exception:
        logger.exception("Document processing failed: %s", document.id)
        raise
