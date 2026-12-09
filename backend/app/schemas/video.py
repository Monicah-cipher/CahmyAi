from uuid import UUID

from pydantic import Field

from app.schemas.common import ORMModel


class ImageVideoRequest(ORMModel):
    image_asset_id: UUID
    audio_asset_id: UUID | None = None
    project_id: UUID | None = None
    duration_seconds: int = Field(default=5, ge=2, le=15)


class VideoGenerationResponse(ORMModel):
    job_id: UUID
    asset_id: UUID
    status: str
    provider: str
    notice: str
