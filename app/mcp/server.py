from uuid import UUID

import jwt
from sqlalchemy import select
from mcp.server.fastmcp import FastMCP
from app.models.outbox_event import OutboxEvent

from app.db.session import SessionLocal
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.organization import Organization
from app.models.user import User
from app.rag.retriever import retrieve_relevant_chunks
from app.services.audit_service import record_audit_event

from app.core.security import decode_access_token
from app.core.permissions import check_user_permission

# Initialize MCP Server
mcp = FastMCP("Company Knowledge Agent")


def authenticate_mcp_user(access_token: str, permission: str, db):
    if not access_token or not access_token.strip():
        raise ValueError("Access token is required")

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

    if user is None:
        raise ValueError("Authenticated user not found")

    if not user.is_active:
        record_audit_event(
            db=db,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            action="mcp.access",
            status="denied",
            resource_type="mcp_tool",
            resource_id=permission,
            details={"reason": "inactive_account"},
        )
        db.commit()
        raise PermissionError("User account is inactive")

    if not check_user_permission(user, permission):
        record_audit_event(
            db=db,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            action="mcp.access",
            status="denied",
            resource_type="mcp_tool",
            resource_id=permission,
            details={"reason": "permission_denied"},
        )
        db.commit()
        raise PermissionError("Permission denied")

    return user


def log_mcp_audit(
    db,
    user,
    action: str,
    status: str,
    resource_type: str | None = None,
    resource_id: str | None = None,
    details: dict | None = None,
    commit: bool = True,
):
    audit_log = record_audit_event(
        db=db,
        organization_id=user.organization_id,
        actor_user_id=user.id,
        action=action,
        status=status,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
    )

    if commit:
        db.commit()

    return audit_log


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

        log_mcp_audit(
            db,
            user,
            "mcp.document.search",
            "success",
            details={"result_count": len(results), "top_k": top_k},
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
            log_mcp_audit(
                db,
                user,
                "mcp.document.details",
                "failure",
                "document",
                str(doc_id),
                {"reason": "document_not_found"},
            )
            return {"error": "Document not found"}

        log_mcp_audit(
            db,
            user,
            "mcp.document.details",
            "success",
            "document",
            str(document.id),
            {"filename": document.filename},
        )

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

        log_mcp_audit(
            db,
            user,
            "mcp.document.list",
            "success",
            details={
                "total": total,
                "returned": len(documents),
                "limit": limit,
                "offset": offset,
            },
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
            log_mcp_audit(
                db,
                user,
                "mcp.document.chunks",
                "failure",
                "document",
                str(doc_id),
                {"reason": "document_not_found"},
            )
            return {"error": "Document not found"}

        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == doc_id)
            .order_by(DocumentChunk.chunk_index.asc())
            .limit(limit)
            .all()
        )

        log_mcp_audit(
            db,
            user,
            "mcp.document.chunks",
            "success",
            "document",
            str(doc_id),
            {"chunks_returned": len(chunks), "limit": limit},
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

        audit_log = log_mcp_audit(
            db,
            user,
            "mcp.document.delete",
            "success",
            "document",
            str(doc_id),
            {
                "filename": filename,
                "file_cleanup": "pending",
            },
            commit=False,
        )
        db.add(
            OutboxEvent(
                event_type="file.cleanup",
                payload={
                    "storage_key": storage_key,
                    "document_id": str(doc_id),
                },
                status="pending",
            )
        )

        db.delete(document)
        db.commit()

        try:
            delete_document_file(storage_key)
            audit_log.details = {
                **(audit_log.details or {}),
                "file_cleanup": "completed",
            }
            db.commit()
            file_deleted = True
        except OSError:
            db.rollback()
            file_deleted = False

        return {
            "success": True,
            "document_id": str(doc_id),
            "filename": filename,
            "database_deleted": True,
            "file_cleanup": "queued",
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    mcp.run()
