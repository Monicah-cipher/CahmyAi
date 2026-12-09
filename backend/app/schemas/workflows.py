from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.schemas.common import ORMModel

WorkflowStepType = Literal[
    "image_demo",
    "speech_synthesis",
    "gemini_text",
    "ollama_text",
    "cloudflare_image",
    "elevenlabs_speech",
]


class WorkflowStep(ORMModel):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    type: WorkflowStepType
    input: dict
    depends_on: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("input")
    @classmethod
    def validate_input(cls, value, info):
        step_type = info.data.get("type")
        if step_type == "image_demo":
            prompt = value.get("prompt")
            ratio = value.get("aspect_ratio", "1:1")
            if not isinstance(prompt, str) or not 3 <= len(prompt.strip()) <= 1000:
                raise ValueError("image_demo steps need a prompt of 3-1000 characters")
            if ratio not in {"1:1", "16:9", "9:16", "4:3", "3:2"}:
                raise ValueError("Unsupported image aspect ratio")
        elif step_type == "speech_synthesis":
            text = value.get("text")
            if not isinstance(text, str) or not 1 <= len(text) <= 2500:
                raise ValueError("speech_synthesis steps need text of 1-2500 characters")
            if value.get("voice", "en-us") not in {"en", "en-us", "en-gb"}:
                raise ValueError("Unsupported speech voice")
            speed = value.get("speed", 160)
            if type(speed) is not int or not 80 <= speed <= 250:
                raise ValueError("Speech speed must be between 80 and 250")
        elif step_type in {"gemini_text", "ollama_text"}:
            prompt = value.get("prompt")
            if not isinstance(prompt, str) or not 3 <= len(prompt.strip()) <= 12000:
                raise ValueError("gemini_text steps need a prompt of 3-12000 characters")
        elif step_type == "cloudflare_image":
            prompt = value.get("prompt")
            if not isinstance(prompt, str) or not 3 <= len(prompt.strip()) <= 1000:
                raise ValueError("cloudflare_image steps need a prompt of 3-1000 characters")
        elif step_type == "elevenlabs_speech":
            text = value.get("text")
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 5000:
                raise ValueError("elevenlabs_speech steps need text of 1-5000 characters")
        return value


class WorkflowDefinition(ORMModel):
    steps: list[WorkflowStep] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def validate_dependencies(self):
        known: set[str] = set()
        for step in self.steps:
            if step.id in known:
                raise ValueError("Workflow step identifiers must be unique")
            if any(dependency not in known for dependency in step.depends_on):
                raise ValueError("Each dependency must refer to an earlier step")
            known.add(step.id)
        return self


class WorkflowCreate(ORMModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    workflow_definition: WorkflowDefinition

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Workflow name cannot be blank")
        return value.strip()


class WorkflowResponse(ORMModel):
    id: UUID
    name: str
    description: str | None
    workflow_definition: dict
    created_at: datetime
    updated_at: datetime


class WorkflowRunResponse(ORMModel):
    id: UUID
    workflow_id: UUID
    status: str
    result: dict
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None
