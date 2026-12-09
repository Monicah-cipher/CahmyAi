from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.common import ORMModel


class ProjectCreate(ORMModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    project_type: str = Field(default="general", max_length=50)


class ProjectUpdate(ORMModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    status: str | None = Field(default=None, max_length=50)


class ProjectResponse(ORMModel):
    id: UUID
    name: str
    description: str | None
    project_type: str
    status: str
    created_at: datetime
    updated_at: datetime
