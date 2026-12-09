from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import CurrentUser, Database
from app.core.config import get_settings
from app.integrations.images import DemoImageProvider
from app.models import Asset, GenerationJob, Project
from app.schemas.images import ImageGenerationRequest, ImageGenerationResponse

router = APIRouter(prefix="/images", tags=["images"])
provider = DemoImageProvider()


@router.post("/generate", response_model=ImageGenerationResponse, status_code=status.HTTP_201_CREATED)
def generate_image(payload: ImageGenerationRequest, db: Database, user: CurrentUser):
    if payload.project_id is not None:
        project = db.scalar(select(Project.id).where(Project.id == payload.project_id, Project.user_id == user.id))
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")

    settings = get_settings()
    relative_path = f"{user.id}/{uuid4().hex}.svg"
    destination = (settings.media_path / relative_path).resolve()
    if not destination.is_relative_to(settings.media_path):
        raise HTTPException(status_code=400, detail="Invalid output location")
    destination.parent.mkdir(parents=True, exist_ok=True)

    job = GenerationJob(
        user_id=user.id,
        project_id=payload.project_id,
        job_type="image_generation",
        provider=provider.name,
        input_data={"prompt": payload.prompt, "aspect_ratio": payload.aspect_ratio},
        status="processing",
        progress=20,
    )
    db.add(job)
    db.flush()
    try:
        content = provider.generate_svg(payload.prompt, payload.aspect_ratio)
        destination.write_bytes(content)
        asset = Asset(
            user_id=user.id,
            project_id=payload.project_id,
            filename=destination.name,
            original_filename=f"cahmyai-demo-{job.id}.svg",
            file_type="image",
            mime_type="image/svg+xml",
            file_size=len(content),
            storage_path=relative_path,
            asset_metadata={"provider": provider.name, "demo": True, "aspect_ratio": payload.aspect_ratio},
        )
        db.add(asset)
        db.flush()
        job.status = "completed"
        job.progress = 100
        job.output_data = {"asset_id": str(asset.id), "demo": True}
        job.completed_at = datetime.now(UTC)
        db.commit()
        return ImageGenerationResponse(
            job_id=job.id,
            asset_id=asset.id,
            status=job.status,
            provider=provider.name,
            demo_notice="This is a decorative local demo illustration, not AI-generated content.",
        )
    except Exception:
        db.rollback()
        destination.unlink(missing_ok=True)
        raise
