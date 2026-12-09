from datetime import datetime
from uuid import UUID

from app.schemas.common import ORMModel


class GenerationJobResponse(ORMModel):
    id: UUID
    project_id: UUID | None
    job_type: str
    provider: str
    input_data: dict
    output_data: dict
    status: str
    progress: int
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None
