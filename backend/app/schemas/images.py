from uuid import UUID

from pydantic import Field

from app.schemas.common import ORMModel


class ImageGenerationRequest(ORMModel):
    prompt: str = Field(min_length=3, max_length=1000)
    project_id: UUID | None = None
    aspect_ratio: str = Field(default="1:1", pattern="^(1:1|16:9|9:16|4:3|3:2)$")


class ImageGenerationResponse(ORMModel):
    job_id: UUID
    asset_id: UUID
    status: str
    provider: str
    demo_notice: str
