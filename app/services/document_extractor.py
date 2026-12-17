import logging
from app.services.document_storage import get_document_path
from docx import Document as DocxDocument
from pypdf import PdfReader

logger = logging.getLogger(__name__)


def extract_document_text(storage_key: str) -> str:
    """
    Extract text from supported PDF and DOCX documents.
    """

    file_path = get_document_path(storage_key)

    if not file_path.exists():
        raise FileNotFoundError(f"Document not found: {file_path}")

    extension = file_path.suffix.lower()

    try:
        # Extract PDF text
        if extension == ".pdf":
            reader = PdfReader(file_path)

            if reader.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported")

            extracted_text = "\n".join(
                page.extract_text() or "" for page in reader.pages
            )

        # Extract DOCX text
        elif extension == ".docx":
            document = DocxDocument(file_path)

            paragraphs = [
                paragraph.text
                for paragraph in document.paragraphs
                if paragraph.text.strip()
            ]

            tables = [
                " | ".join(cell.text.strip() for cell in row.cells)
                for table in document.tables
                for row in table.rows
            ]

            extracted_text = "\n".join(paragraphs + tables)

        else:
            raise ValueError(f"Unsupported document format: {extension}")

        # Normalize extracted text
        extracted_text = "\n".join(
            line.strip() for line in extracted_text.splitlines() if line.strip()
        )

        if not extracted_text.strip():
            raise ValueError("No readable text found in document")

        return extracted_text

    except Exception:
        logger.exception(
            "Text extraction failed: %s",
            file_path,
        )
        raise
