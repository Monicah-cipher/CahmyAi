import logging
import subprocess
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import CurrentUser, Database
from app.core.config import get_settings
from app.integrations.speech import LocalEspeakProvider
from app.models import Asset, GenerationJob, Project
from app.schemas.speech import SpeechGenerationRequest, SpeechGenerationResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/voice", tags=["voice"])
provider = LocalEspeakProvider()


@router.get("/options")
def voice_options():
    return {
        "provider": provider.name,
        "voices": [{"label": label, "id": voice} for label, voice in provider.voices.items()],
        "languages": ["en"],
        "local_only": True,
    }


@router.post("/generate", response_model=SpeechGenerationResponse, status_code=status.HTTP_201_CREATED)
def generate_speech(payload: SpeechGenerationRequest, db: Database, user: CurrentUser):
    if payload.project_id is not None:
        project = db.scalar(select(Project.id).where(Project.id == payload.project_id, Project.user_id == user.id))
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")

    settings = get_settings()
    relative_path = f"{user.id}/{uuid4().hex}.wav"
    destination = (settings.media_path / relative_path).resolve()
    if not destination.is_relative_to(settings.media_path):
        raise HTTPException(status_code=400, detail="Invalid output location")
    destination.parent.mkdir(parents=True, exist_ok=True)

    job = GenerationJob(
        user_id=user.id,
        project_id=payload.project_id,
        job_type="speech_generation",
        provider=provider.name,
        input_data={"voice": payload.voice, "speed": payload.speed},
        status="processing",
        progress=15,
    )
    db.add(job)
    db.flush()
    try:
        content = provider.generate_speech(
            payload.text,
            payload.voice,
            payload.speed,
            payload.pitch,
            payload.word_gap,
        )
        destination.write_bytes(content)
        asset = Asset(
            user_id=user.id,
            project_id=payload.project_id,
            filename=destination.name,
            original_filename=f"cahmyai-speech-{job.id}.wav",
            file_type="audio",
            mime_type="audio/wav",
            file_size=len(content),
            storage_path=relative_path,
            asset_metadata={"provider": provider.name, "engine": "eSpeak NG"},
        )
        db.add(asset)
        db.flush()
        job.status = "completed"
        job.progress = 100
        job.output_data = {"asset_id": str(asset.id)}
        job.completed_at = datetime.now(UTC)
        db.commit()
        return SpeechGenerationResponse(
            job_id=job.id,
            asset_id=asset.id,
            provider=provider.name,
            notice="Speech synthesized locally with eSpeak NG. This is not an AI voice.",
        )
    except FileNotFoundError:
        db.rollback()
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=503, detail="Install espeak-ng to enable local speech synthesis") from None
    except subprocess.TimeoutExpired:
        db.rollback()
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=504, detail="Speech synthesis timed out") from None
    except (subprocess.CalledProcessError, RuntimeError):
        db.rollback()
        destination.unlink(missing_ok=True)
        logger.exception("Local speech synthesis failed for job %s", job.id)
        raise HTTPException(status_code=502, detail="Local speech synthesis failed") from None
