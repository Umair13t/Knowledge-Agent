from uuid import UUID

import jwt
from sqlalchemy import select
from mcp.server.fastmcp import FastMCP

from app.db.session import SessionLocal
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.organization import Organization
from app.models.user import User
from app.rag.retriever import retrieve_relevant_chunks
from app.services.document_storage import delete_document_file

from app.core.security import decode_access_token
from app.core.permissions import check_user_permission

# Initialize MCP Server
mcp = FastMCP("Company Knowledge Agent")


def authenticate_mcp_user(access_token: str, permission: str, db):
    try:
        payload = decode_access_token(access_token)

        user_id = UUID(payload["sub"])
        organization_id = UUID(payload["organization_id"])

    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError):
        raise ValueError("Invalid or expired access token")

    user = db.scalar(
        select(User).where(
            User.id == user_id,
            User.organization_id == organization_id,
        )
    )

    if not user:
        raise ValueError("Authenticated user not found")

    if not check_user_permission(user, permission):
        raise PermissionError("Permission denied")

    return user


@mcp.tool()
def search_company_documents(
    query: str,
    access_token: str,
    top_k: int = 5,
) -> dict:
    """Search authenticated organization's documents."""

    if not query or not query.strip():
        return {"error": "Query cannot be empty"}

    if not 1 <= top_k <= 20:
        return {"error": "top_k must be between 1 and 20"}

    db = SessionLocal()
    try:
        user = authenticate_mcp_user(access_token, "documents:read", db)

        results = retrieve_relevant_chunks(
            db=db,
            organization_id=user.organization_id,
            query=query,
            top_k=top_k,
        )

        return {
            "query": query,
            "total_results": len(results),
            "results": results,
        }
    finally:
        db.close()


@mcp.tool()
def get_document_details(
    document_id: str,
    access_token: str,
) -> dict:
    """Get details of a document in the authenticated organization."""

    try:
        doc_id = UUID(document_id)
    except ValueError:
        return {"error": "Invalid document_id"}

    db = SessionLocal()
    try:
        user = authenticate_mcp_user(access_token, "documents:read", db)

        document = (
            db.query(Document)
            .filter(
                Document.id == doc_id,
                Document.organization_id == user.organization_id,
            )
            .first()
        )

        if not document:
            return {"error": "Document not found"}

        return {
            "document_id": str(document.id),
            "filename": document.filename,
            "content_type": document.content_type,
            "file_size": document.file_size,
            "status": document.status,
            "uploaded_by": str(document.uploaded_by),
            "created_at": (
                document.created_at.isoformat() if document.created_at else None
            ),
        }
    finally:
        db.close()


@mcp.tool()
def list_company_documents(
    access_token: str,
    limit: int = 10,
    offset: int = 0,
) -> dict:
    """List documents in the authenticated organization."""

    if not 1 <= limit <= 100:
        return {"error": "Limit must be between 1 and 100"}

    if offset < 0:
        return {"error": "Offset cannot be negative"}

    db = SessionLocal()
    try:
        user = authenticate_mcp_user(access_token, "documents:read", db)

        query = db.query(Document).filter(
            Document.organization_id == user.organization_id
        )

        total = query.count()

        documents = (
            query.order_by(Document.created_at.desc()).offset(offset).limit(limit).all()
        )

        return {
            "total_documents": total,
            "limit": limit,
            "offset": offset,
            "results": [
                {
                    "document_id": str(doc.id),
                    "filename": doc.filename,
                    "content_type": doc.content_type,
                    "file_size": doc.file_size,
                    "status": doc.status,
                    "created_at": (
                        doc.created_at.isoformat() if doc.created_at else None
                    ),
                }
                for doc in documents
            ],
        }
    finally:
        db.close()


@mcp.tool()
def get_document_chunks(
    document_id: str,
    access_token: str,
    limit: int = 10,
) -> dict:
    """Retrieve chunks from an authenticated organization's document."""

    try:
        doc_id = UUID(document_id)
    except ValueError:
        return {"error": "Invalid document_id"}

    if not 1 <= limit <= 100:
        return {"error": "Limit must be between 1 and 100"}

    db = SessionLocal()
    try:
        user = authenticate_mcp_user(access_token, "documents:read", db)

        document = (
            db.query(Document)
            .filter(
                Document.id == doc_id,
                Document.organization_id == user.organization_id,
            )
            .first()
        )

        if not document:
            return {"error": "Document not found"}

        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == doc_id)
            .order_by(DocumentChunk.chunk_index.asc())
            .limit(limit)
            .all()
        )

        return {
            "document_id": str(doc_id),
            "filename": document.filename,
            "total_chunks_returned": len(chunks),
            "results": [
                {
                    "chunk_id": str(chunk.id),
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "char_count": chunk.char_count,
                }
                for chunk in chunks
            ],
        }
    finally:
        db.close()


@mcp.tool()
def delete_company_document(
    document_id: str,
    access_token: str,
) -> dict:
    """Delete a document belonging to the authenticated organization."""

    try:
        doc_id = UUID(document_id)
    except ValueError:
        return {"error": "Invalid document_id"}

    db = SessionLocal()
    try:
        user = authenticate_mcp_user(access_token, "documents:delete", db)

        document = (
            db.query(Document)
            .filter(
                Document.id == doc_id,
                Document.organization_id == user.organization_id,
            )
            .first()
        )

        if not document:
            return {"error": "Document not found"}

        storage_key = document.storage_key
        filename = document.filename

        db.delete(document)
        db.commit()

        try:
            delete_document_file(storage_key)
            file_deleted = True
        except OSError:
            file_deleted = False

        return {
            "success": True,
            "document_id": str(doc_id),
            "filename": filename,
            "database_deleted": True,
            "file_deleted": file_deleted,
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    mcp.run()
