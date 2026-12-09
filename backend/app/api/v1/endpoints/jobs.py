from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.api.dependencies import CurrentUser, Database
from app.models import GenerationJob
from app.schemas.jobs import GenerationJobResponse

router = APIRouter(prefix="/jobs", tags=["generation jobs"])


@router.get("", response_model=list[GenerationJobResponse])
def list_jobs(
    db: Database,
    user: CurrentUser,
    status_filter: str | None = Query(default=None, alias="status", pattern="^(pending|queued|processing|completed|failed|cancelled)$"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    query = select(GenerationJob).where(GenerationJob.user_id == user.id).order_by(GenerationJob.created_at.desc())
    if status_filter:
        query = query.where(GenerationJob.status == status_filter)
    return db.scalars(query.offset(offset).limit(limit)).all()


@router.get("/{job_id}", response_model=GenerationJobResponse)
def get_job(job_id: UUID, db: Database, user: CurrentUser):
    job = db.scalar(select(GenerationJob).where(GenerationJob.id == job_id, GenerationJob.user_id == user.id))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/{job_id}/cancel", response_model=GenerationJobResponse)
def cancel_job(job_id: UUID, db: Database, user: CurrentUser):
    job = db.scalar(select(GenerationJob).where(GenerationJob.id == job_id, GenerationJob.user_id == user.id))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status not in {"pending", "queued"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only jobs that have not started can be cancelled",
        )
    job.status = "cancelled"
    db.commit()
    db.refresh(job)
    return job
