from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import require_permission
from app.db.session import get_db
from app.models.document import Document
from app.models.user import User
from app.schemas.document import DocumentResponse
from app.services.document_hash import calculate_sha256
from app.services.document_storage import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE,
    save_document,
    delete_document_file,
)
from app.services.document_processor import process_document

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/", response_model=DocumentResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    user: User = Depends(require_permission("documents:write")),
    db: Session = Depends(get_db),
):
    # 1. Validate file type
    extension = Path(file.filename or "").suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Only PDF and DOCX files are allowed")

    if file.content_type not in (
        ALLOWED_EXTENSIONS[extension],
        "application/octet-stream",
    ):
        raise HTTPException(400, "Invalid file content type")

    # 2. Read file content
    file_content = await file.read()

    if not file_content:
        raise HTTPException(400, "File cannot be empty")

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(413, "Maximum file size is 10 MB")

    # 3. Calculate SHA-256
    sha256 = calculate_sha256(file_content)

    # 4. Check duplicate within organization
    existing_document = db.scalar(
        select(Document.id).where(
            Document.organization_id == user.organization_id,
            Document.sha256 == sha256,
        )
    )

    if existing_document:
        await file.close()
        raise HTTPException(
            status_code=409,
            detail="This document has already been uploaded",
        )

    # 5. Reset file pointer
    await file.seek(0)

    # 6. Save physical file
    file_data = await save_document(user.organization_id, file)

    # 7. Create database record
    document = Document(
        organization_id=user.organization_id,
        uploaded_by=user.id,
        filename=file_data["filename"],
        storage_key=file_data["storage_key"],
        content_type=file_data["content_type"],
        file_size=file_data["file_size"],
        sha256=sha256,
        status="uploaded",
    )

    try:
        db.add(document)
        db.commit()
        db.refresh(document)

    except IntegrityError as exc:
        db.rollback()
        delete_document_file(file_data["storage_key"])

        if "uq_documents_org_sha256" in str(exc.orig):
            raise HTTPException(
                409,
                "This document has already been uploaded",
            ) from exc

        raise HTTPException(500, "Document could not be saved") from exc

    except Exception as exc:
        db.rollback()
        delete_document_file(file_data["storage_key"])
        raise HTTPException(
            500,
            "Document could not be saved",
        ) from exc

    # 8. Process document through RAG pipeline
    document = process_document(db, document)

    return document


@router.get("/", response_model=list[DocumentResponse])
def list_documents(
    user: User = Depends(require_permission("documents:read")),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(Document)
        .where(Document.organization_id == user.organization_id)
        .order_by(Document.created_at.desc())
    ).all()


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: UUID,
    user: User = Depends(require_permission("documents:read")),
    db: Session = Depends(get_db),
):
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.organization_id == user.organization_id,
        )
    )

    if not document:
        raise HTTPException(404, "Document not found")

    return document


@router.delete("/{document_id}")
def remove_document(
    document_id: UUID,
    user: User = Depends(require_permission("documents:delete")),
    db: Session = Depends(get_db),
):
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.organization_id == user.organization_id,
        )
    )

    if not document:
        raise HTTPException(404, "Document not found")

    storage_key = document.storage_key

    try:
        db.delete(document)
        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(500, "Document deletion failed")

    delete_document_file(storage_key)

    return {"message": "Document deleted successfully"}
