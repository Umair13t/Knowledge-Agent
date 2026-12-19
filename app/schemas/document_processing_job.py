from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DocumentProcessingJobResponse(BaseModel):
    id: UUID
    organization_id: UUID
    document_id: UUID
    task_id: str | None
    status: str
    retry_count: int
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)
