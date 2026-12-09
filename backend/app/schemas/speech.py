from uuid import UUID

from pydantic import Field

from app.schemas.common import ORMModel


class SpeechGenerationRequest(ORMModel):
    text: str = Field(min_length=1, max_length=2500)
    voice: str = Field(default="en-us", pattern="^(en-us|en-gb|en)$")
    speed: int = Field(default=160, ge=80, le=250)
    pitch: int = Field(default=50, ge=0, le=99)
    word_gap: int = Field(default=10, ge=0, le=100)
    project_id: UUID | None = None


class SpeechGenerationResponse(ORMModel):
    job_id: UUID
    asset_id: UUID
    provider: str
    notice: str
