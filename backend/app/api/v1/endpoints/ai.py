import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool
from sqlalchemy import select

from app.api.dependencies import CurrentUser, Database
from app.integrations.ai_base import ProviderUnavailableError
from app.integrations.registry import registry
from app.models import Asset, GenerationJob, Project
from app.schemas.ai import (
    AISpeechRequest,
    AISpeechResponse,
    AIImageRequest,
    TextGenerateRequest,
    TextGenerateResponse,
)
from app.storage import resolve_storage_path

router = APIRouter(prefix="/ai", tags=["AI providers"])


@router.get("/providers")
def ai_providers():
    return {"providers": registry.statuses(), "health": registry.health()}


@router.get("/health")
def ai_health():
    return registry.health()


@router.post("/text/generate", response_model=TextGenerateResponse)
def generate_text(payload: TextGenerateRequest, user: CurrentUser):
    try:
        provider = registry.ollama if payload.provider == "ollama" else registry.gemini
        result = provider.generate_text(
            payload.prompt,
            system_prompt=payload.system_prompt,
            temperature=payload.temperature,
        )
        return TextGenerateResponse(provider=provider.name, **result)
    except ProviderUnavailableError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from None


@router.post("/images/generate", status_code=status.HTTP_201_CREATED)
def generate_ai_image(payload: AIImageRequest, db: Database, user: CurrentUser):
    prompt = payload.prompt
    provider = payload.provider
    width = payload.width
    height = payload.height
    project_id = payload.project_id

    if project_id:
        project_uuid = project_id
        project = db.scalar(select(Project.id).where(Project.id == project_uuid, Project.user_id == user.id))
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")
    else:
        project_uuid = None

    job = GenerationJob(
        user_id=user.id,
        project_id=project_uuid,
        job_type="ai_image_generation",
        provider={
            "cloudflare": registry.cloudflare.name,
            "comfyui": registry.comfyui.name,
            "local-demo": registry.local_demo.name,
        }[provider],
        input_data={"prompt": prompt, "width": width, "height": height, "provider": provider},
        status="processing",
        progress=20,
    )
    db.add(job)
    db.flush()
    try:
        if provider == "cloudflare":
            result = registry.cloudflare.generate_image(prompt.strip(), width, height)
        elif provider == "comfyui":
            result = registry.comfyui.generate_image(prompt.strip(), width, height)
        else:
            ratio = "1:1"
            if width * 9 == height * 16:
                ratio = "16:9"
            elif width * 16 == height * 9:
                ratio = "9:16"
            content = registry.local_demo.generate_svg(prompt.strip(), ratio)
            result = {"bytes": content, "mime_type": "image/svg+xml", "model": "local-demo", "mock": True}

        content = result["bytes"]
        extension = (
            ".png"
            if result["mime_type"] == "image/png"
            else ".jpg"
            if result["mime_type"] == "image/jpeg"
            else ".webp"
            if result["mime_type"] == "image/webp"
            else ".svg"
        )
        relative_path = f"{user.id}/{uuid.uuid4().hex}{extension}"
        destination = resolve_storage_path(relative_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        asset = Asset(
            user_id=user.id,
            project_id=project_uuid,
            filename=destination.name,
            original_filename=f"cahmyai-ai-image-{job.id}{extension}",
            file_type="image",
            mime_type=result["mime_type"],
            file_size=len(content),
            storage_path=relative_path,
            asset_metadata={
                "provider": job.provider,
                "model": result["model"],
                "mock": result["mock"],
                "prompt": prompt.strip(),
                **({"width": width, "height": height} if provider != "cloudflare" else {}),
            },
        )
        db.add(asset)
        db.flush()
        job.status = "completed"
        job.progress = 100
        job.output_data = {"asset_id": str(asset.id), "mock": result["mock"]}
        job.completed_at = datetime.now(UTC)
        db.commit()
        return {
            "job_id": str(job.id),
            "asset_id": str(asset.id),
            "provider": job.provider,
            "model": result["model"],
            "mock": result["mock"],
            "status": "completed",
        }
    except ProviderUnavailableError as error:
        db.rollback()
        db.add(job)
        job.status = "failed"
        job.error_message = str(error)
        job.completed_at = datetime.now(UTC)
        job.progress = 100
        db.commit()
        raise HTTPException(status_code=error.status_code, detail=str(error)) from None
    except Exception:
        db.rollback()
        raise


@router.post("/speech/generate", response_model=AISpeechResponse, status_code=status.HTTP_201_CREATED)
def generate_ai_speech(payload: AISpeechRequest, db: Database, user: CurrentUser):
    if payload.project_id:
        project = db.scalar(select(Project.id).where(Project.id == payload.project_id, Project.user_id == user.id))
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")
    job = GenerationJob(
        user_id=user.id,
        project_id=payload.project_id,
        job_type="ai_speech_generation",
        provider=payload.provider,
        input_data={"voice": payload.voice_id or payload.voice, "speed": payload.speed},
        status="processing",
        progress=20,
    )
    db.add(job)
    db.flush()
    try:
        if payload.provider == "elevenlabs":
            if not payload.voice_id:
                voices = registry.elevenlabs.list_voices()
                if not voices:
                    raise ProviderUnavailableError("elevenlabs", "ElevenLabs returned no available voices")
                payload.voice_id = voices[0]["voice_id"]
            result = registry.elevenlabs.generate_speech(payload.text, payload.voice_id)
        else:
            content = registry.local_espeak.generate_speech(payload.text, payload.voice, payload.speed)
            result = {"bytes": content, "mime_type": "audio/wav", "model": "local-espeak", "mock": False}
        extension = ".mp3" if result["mime_type"] == "audio/mpeg" else ".wav"
        relative_path = f"{user.id}/{uuid.uuid4().hex}{extension}"
        destination = resolve_storage_path(relative_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(result["bytes"])
        asset = Asset(
            user_id=user.id,
            project_id=payload.project_id,
            filename=destination.name,
            original_filename=f"cahmyai-speech-{job.id}{extension}",
            file_type="audio",
            mime_type=result["mime_type"],
            file_size=len(result["bytes"]),
            storage_path=relative_path,
            asset_metadata={
                "provider": payload.provider,
                "model": result["model"],
                "mock": result["mock"],
                "text": payload.text[:1000],
                "voice": payload.voice_id or payload.voice,
            },
        )
        db.add(asset)
        db.flush()
        job.status = "completed"
        job.progress = 100
        job.output_data = {"asset_id": str(asset.id), "mock": result["mock"]}
        job.completed_at = datetime.now(UTC)
        db.commit()
        return AISpeechResponse(
            job_id=job.id,
            asset_id=asset.id,
            provider=payload.provider,
            model=result["model"],
            mock=result["mock"],
        )
    except ProviderUnavailableError as error:
        db.rollback()
        db.add(job)
        job.status = "failed"
        job.error_message = str(error)
        job.completed_at = datetime.now(UTC)
        job.progress = 100
        db.commit()
        raise HTTPException(status_code=error.status_code, detail=str(error)) from None


@router.get("/elevenlabs/voices")
def elevenlabs_voices():
    try:
        return {"provider": "elevenlabs", "voices": registry.elevenlabs.list_voices()}
    except ProviderUnavailableError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from None


@router.post("/transcription/create")
async def create_transcription(
    db: Database,
    user: CurrentUser,
    file: UploadFile = File(...),
    language: str | None = None,
    save_as_asset: bool = False,
    project_id: str | None = None,
    provider: str = "groq",
):
    content = await file.read(25 * 1024 * 1024 + 1)
    await file.close()
    if len(content) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Transcription uploads are limited to 25 MB")
    filename = (file.filename or "audio").lower()
    if not filename.endswith((".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".wav", ".webm", ".ogg", ".flac")):
        raise HTTPException(status_code=415, detail="Unsupported transcription audio format")
    if provider not in {"groq", "faster-whisper"}:
        raise HTTPException(status_code=422, detail="Unsupported transcription provider")

    project_uuid = None
    if project_id:
        from uuid import UUID
        try:
            project_uuid = UUID(project_id)
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid project ID") from None
        project = db.scalar(select(Project.id).where(Project.id == project_uuid, Project.user_id == user.id))
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")

    job = GenerationJob(
        user_id=user.id,
        project_id=project_uuid,
        job_type="audio_transcription",
        provider=provider,
        input_data={"filename": filename, "language": language},
        status="processing",
        progress=20,
    )
    db.add(job)
    db.flush()
    try:
        transcription_provider = registry.groq if provider == "groq" else registry.faster_whisper
        result = await run_in_threadpool(transcription_provider.transcribe, filename, content, language)
        asset_id = None
        if save_as_asset:
            relative_path = f"{user.id}/{uuid.uuid4().hex}.txt"
            destination = resolve_storage_path(relative_path)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(result["text"], encoding="utf-8")
            asset = Asset(
                user_id=user.id,
                project_id=project_uuid,
                filename=destination.name,
                original_filename=f"transcript-{job.id}.txt",
                file_type="text",
                mime_type="text/plain",
                file_size=len(result["text"].encode("utf-8")),
                storage_path=relative_path,
                asset_metadata={"provider": provider, "mock": result["mock"], "source_filename": filename},
            )
            db.add(asset)
            db.flush()
            asset_id = str(asset.id)
        job.status = "completed"
        job.progress = 100
        job.output_data = {"asset_id": asset_id, "mock": result["mock"]}
        job.completed_at = datetime.now(UTC)
        db.commit()
        return {
            "job_id": str(job.id),
            "asset_id": asset_id,
            "provider": provider,
            "model": result["model"],
            "mock": result["mock"],
            "text": result["text"],
            "language": result["language"],
            "duration": result["duration"],
            "segments": result["segments"],
        }
    except ProviderUnavailableError as error:
        db.rollback()
        db.add(job)
        job.status = "failed"
        job.error_message = str(error)
        job.completed_at = datetime.now(UTC)
        job.progress = 100
        db.commit()
        raise HTTPException(status_code=error.status_code, detail=str(error)) from None
