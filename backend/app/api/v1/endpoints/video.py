import json
import logging
import shutil
import subprocess
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import CurrentUser, Database
from app.core.config import get_settings
from app.models import Asset, GenerationJob, Project
from app.schemas.video import ImageVideoRequest, VideoGenerationResponse
from app.storage import resolve_storage_path

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/video", tags=["video"])
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg"}


def owned_asset(asset_id, user_id, db: Database) -> Asset:
    asset = db.scalar(select(Asset).where(Asset.id == asset_id, Asset.user_id == user_id))
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    return asset


@router.post("/image-to-video", response_model=VideoGenerationResponse, status_code=status.HTTP_201_CREATED)
def image_to_video(payload: ImageVideoRequest, db: Database, user: CurrentUser):
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise HTTPException(status_code=503, detail="FFmpeg and FFprobe are required for video rendering")

    image = owned_asset(payload.image_asset_id, user.id, db)
    if image.file_type != "image" or resolve_storage_path(image.storage_path).suffix.lower() not in IMAGE_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Choose a supported raster image")
    image_path = resolve_storage_path(image.storage_path)
    if not image_path.is_file():
        raise HTTPException(status_code=404, detail="Image file not found")

    audio = None
    audio_path = None
    if payload.audio_asset_id:
        audio = owned_asset(payload.audio_asset_id, user.id, db)
        if audio.file_type != "audio" or resolve_storage_path(audio.storage_path).suffix.lower() not in AUDIO_EXTENSIONS:
            raise HTTPException(status_code=415, detail="Choose a supported audio file")
        audio_path = resolve_storage_path(audio.storage_path)
        if not audio_path.is_file():
            raise HTTPException(status_code=404, detail="Audio file not found")

    if payload.project_id:
        project = db.scalar(select(Project.id).where(Project.id == payload.project_id, Project.user_id == user.id))
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")

    settings = get_settings()
    relative_path = f"{user.id}/{uuid4().hex}.mp4"
    output_path = resolve_storage_path(relative_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    job = GenerationJob(
        user_id=user.id,
        project_id=payload.project_id,
        job_type="image_to_video",
        provider="ffmpeg-still-animation",
        input_data={
            "image_asset_id": str(image.id),
            "audio_asset_id": str(audio.id) if audio else None,
            "duration_seconds": payload.duration_seconds,
        },
        status="processing",
        progress=10,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-loop",
        "1",
        "-framerate",
        "24",
        "-i",
        str(image_path),
    ]
    if audio_path:
        command.extend(["-i", str(audio_path)])
    command.extend(
        [
            "-t",
            str(payload.duration_seconds),
            "-vf",
            "scale=1440:810:force_original_aspect_ratio=increase,crop=1440:810,"
            "zoompan=z='min(zoom+0.001,1.12)':d=1:s=1280x720:fps=24,setsar=1",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-threads",
            "1",
        ]
    )
    if audio_path:
        command.extend(["-map", "0:v:0", "-map", "1:a:0", "-af", "apad", "-c:a", "aac", "-b:a", "128k"])
    else:
        command.extend(["-an"])
    command.extend(["-movflags", "+faststart", str(output_path)])

    try:
        subprocess.run(command, check=True, capture_output=True, timeout=120)
        if not output_path.is_file() or output_path.stat().st_size == 0:
            raise RuntimeError("Renderer produced no output file")
        probe = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "json",
                str(output_path),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )
        duration = float(json.loads(probe.stdout)["format"]["duration"])
        if duration <= 0:
            raise RuntimeError("Rendered video has no duration")
        result_asset = Asset(
            user_id=user.id,
            project_id=payload.project_id,
            filename=output_path.name,
            original_filename=f"cahmyai-video-{job.id}.mp4",
            file_type="video",
            mime_type="video/mp4",
            file_size=output_path.stat().st_size,
            storage_path=relative_path,
            asset_metadata={"provider": "ffmpeg-still-animation", "duration_seconds": duration},
        )
        db.add(result_asset)
        db.flush()
        job.status = "completed"
        job.progress = 100
        job.output_data = {"asset_id": str(result_asset.id), "duration_seconds": duration}
        job.completed_at = datetime.now(UTC)
        db.commit()
        return VideoGenerationResponse(
            job_id=job.id,
            asset_id=result_asset.id,
            status="completed",
            provider="ffmpeg-still-animation",
            notice="Rendered as an animated still image with FFmpeg; this is not AI-generated motion video.",
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, RuntimeError, ValueError, KeyError) as error:
        output_path.unlink(missing_ok=True)
        job.status = "failed"
        job.error_message = "FFmpeg could not render this media."
        db.commit()
        logger.warning("Video rendering failed for job %s: %s", job.id, type(error).__name__)
        raise HTTPException(status_code=422, detail=job.error_message) from None
