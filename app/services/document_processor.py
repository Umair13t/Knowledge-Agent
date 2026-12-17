import logging

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.services.document_extractor import extract_document_text
from app.rag.chunking import chunk_text
from app.services.embedding_service import generate_embedding

logger = logging.getLogger(__name__)


def process_document(db: Session, document: Document) -> Document:
    document.status = "processing"
    db.commit()

    try:
        # 1. Extract text from PDF/DOCX
        extracted_text = extract_document_text(document.storage_key)

        # 2. Split extracted text into chunks
        chunks = chunk_text(
            extracted_text,
            chunk_size=1000,
            overlap=150,
        )

        if not chunks:
            raise ValueError("No chunks generated from document")

        # 3. Remove previous chunks if document is reprocessed
        db.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == document.id)
        )

        # 4. Generate embeddings and store chunks in PostgreSQL
        for index, content in enumerate(chunks):
            embedding = generate_embedding(content)

            db.add(
                DocumentChunk(
                    document_id=document.id,
                    chunk_index=index,
                    content=content,
                    char_count=len(content),
                    embedding=embedding,
                )
            )

        # 5. Mark document as completed
        document.status = "completed"

        db.commit()
        db.refresh(document)

        return document

    except Exception:
        db.rollback()

        logger.exception(
            "Document processing failed: %s",
            document.id,
        )

        # Preserve the document and mark it as failed
        failed_document = db.scalar(select(Document).where(Document.id == document.id))

        if failed_document:
            failed_document.status = "failed"
            db.commit()
            db.refresh(failed_document)
            return failed_document

        raise
