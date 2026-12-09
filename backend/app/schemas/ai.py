from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.common import ORMModel


class TextGenerateRequest(ORMModel):
    prompt: str = Field(min_length=3, max_length=12000)
    system_prompt: str | None = Field(default=None, max_length=4000)
    provider: Literal["gemini", "ollama"] = "ollama"
    temperature: float = Field(default=0.7, ge=0, le=2)


class TextGenerateResponse(ORMModel):
    text: str
    provider: str
    model: str
    mock: bool
    usage: dict


class AISpeechRequest(ORMModel):
    text: str = Field(min_length=1, max_length=5000)
    provider: Literal["elevenlabs", "local-espeak"] = "local-espeak"
    voice_id: str | None = Field(default=None, max_length=128)
    voice: str = Field(default="en-us", max_length=32)
    speed: int = Field(default=160, ge=80, le=250)
    project_id: UUID | None = None


class AISpeechResponse(ORMModel):
    job_id: UUID
    asset_id: UUID
    provider: str
    model: str
    mock: bool


class TranscriptionRequest(ORMModel):
    language: str | None = Field(default=None, max_length=16)
    provider: Literal["groq"] = "groq"
    save_as_asset: bool = False
    project_id: UUID | None = None


class AIImageRequest(ORMModel):
    prompt: str = Field(min_length=3, max_length=1000)
    provider: Literal["cloudflare", "comfyui", "local-demo"] = "comfyui"
    width: int = Field(default=1024, ge=256, le=2048)
    height: int = Field(default=1024, ge=256, le=2048)
    project_id: UUID | None = None
