from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.common import ORMModel


class AssetUpdate(ORMModel):
    original_filename: str | None = Field(default=None, min_length=1, max_length=255)
    project_id: UUID | None = None

    @field_validator("original_filename")
    @classmethod
    def validate_original_filename(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Filename must not be null")
        value = value.strip()
        if not value:
            raise ValueError("Filename must not be empty")
        return value


class AssetResponse(ORMModel):
    id: UUID
    project_id: UUID | None
    filename: str
    original_filename: str
    file_type: str
    mime_type: str
    file_size: int
    asset_metadata: dict
    created_at: datetime
