import os
import uuid
from pathlib import Path

import aiofiles
from fastapi import HTTPException, UploadFile

STORAGE_ROOT = Path("storage").resolve() / "organizations"

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


async def save_document(
    organization_id: uuid.UUID,
    upload: UploadFile,
):
    original_filename = Path(upload.filename or "").name

    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Only PDF and DOCX files are allowed")

    if upload.content_type not in (
        ALLOWED_EXTENSIONS[extension],
        "application/octet-stream",
    ):
        raise HTTPException(400, "Invalid file content type")

    organization_dir = STORAGE_ROOT / str(organization_id)
    organization_dir.mkdir(parents=True, exist_ok=True)

    file_id = uuid.uuid4()
    storage_filename = f"{file_id}{extension}"

    file_path = organization_dir / storage_filename

    file_size = 0
    first_chunk = b""

    try:
        async with aiofiles.open(file_path, "wb") as file:
            while True:
                chunk = await upload.read(1024 * 1024)

                if not chunk:
                    break

                if not first_chunk:
                    first_chunk = chunk[:8]

                file_size += len(chunk)

                if file_size > MAX_FILE_SIZE:
                    raise HTTPException(413, "Maximum file size is 10 MB")

                await file.write(chunk)

        if extension == ".pdf" and not first_chunk.startswith(b"%PDF-"):
            raise HTTPException(400, "Invalid PDF file")

        if extension == ".docx" and not first_chunk.startswith(b"PK"):
            raise HTTPException(400, "Invalid DOCX file")

        storage_key = f"organizations/{organization_id}/{storage_filename}"

        return {
            "filename": original_filename[:255],
            "storage_key": storage_key,
            "content_type": ALLOWED_EXTENSIONS[extension],
            "file_size": file_size,
        }

    except Exception:
        if file_path.exists():
            os.remove(file_path)
        raise

    finally:
        await upload.close()


def get_document_path(storage_key: str) -> Path:
    path = (STORAGE_ROOT.parent / storage_key).resolve()

    if not path.is_relative_to(STORAGE_ROOT):
        raise HTTPException(400, "Invalid storage path")

    return path


def delete_document_file(storage_key: str):
    path = get_document_path(storage_key)

    if path.exists() and path.is_file():
        path.unlink()
