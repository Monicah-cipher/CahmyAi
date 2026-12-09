from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.common import ORMModel

TrackType = Literal["video", "audio", "image", "text", "caption"]
AspectRatio = Literal["16:9", "9:16", "1:1", "4:3"]


class TimelineTrackInput(ORMModel):
    asset_id: UUID | None = None
    track_type: TrackType
    start_time: float = Field(ge=0, le=86400)
    duration: float = Field(gt=0, le=86400)
    position: int = Field(ge=0, le=99)
    properties: dict = Field(default_factory=dict)


class TimelineUpdate(ORMModel):
    aspect_ratio: AspectRatio = "16:9"
    tracks: list[TimelineTrackInput] = Field(max_length=1000)


class TimelineTrackResponse(ORMModel):
    id: UUID
    asset_id: UUID | None
    track_type: TrackType
    start_time: float
    duration: float
    position: int
    properties: dict


class TimelineResponse(ORMModel):
    project_id: UUID
    aspect_ratio: AspectRatio
    tracks: list[TimelineTrackResponse]
