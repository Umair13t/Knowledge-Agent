import uuid
from datetime import datetime, timezone
from app.core.document_status import DocumentStatus
from sqlalchemy import String, DateTime, ForeignKey, BigInteger
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import (
    String,
    DateTime,
    ForeignKey,
    BigInteger,
    UniqueConstraint,
)

from app.db.base import Base
from sqlalchemy import String


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )

    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), nullable=False
    )
    sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "sha256",
            name="uq_documents_org_sha256",
        ),
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)

    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)

    content_type: Mapped[str] = mapped_column(String(100), nullable=False)

    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)

    status: Mapped[str] = mapped_column(
        String(30),
        default=DocumentStatus.UPLOADED.value,
        nullable=False,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
