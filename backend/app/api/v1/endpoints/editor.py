from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.dependencies import CurrentUser, Database
from app.models import Asset, MediaTrack, Project
from app.schemas.editor import TimelineResponse, TimelineTrackResponse, TimelineUpdate

router = APIRouter(prefix="/editor", tags=["media editor"])


def get_owned_project(project_id: UUID, db: Database, user_id: UUID) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id, Project.user_id == user_id))
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.get("/projects/{project_id}", response_model=TimelineResponse)
def get_timeline(project_id: UUID, db: Database, user: CurrentUser):
    project = get_owned_project(project_id, db, user.id)
    tracks = db.scalars(
        select(MediaTrack).where(MediaTrack.project_id == project.id).order_by(MediaTrack.position, MediaTrack.start_time)
    ).all()
    return TimelineResponse(
        project_id=project.id,
        aspect_ratio=project.editor_settings.get("aspect_ratio", "16:9"),
        tracks=tracks,
    )


@router.put("/projects/{project_id}", response_model=TimelineResponse)
def save_timeline(project_id: UUID, payload: TimelineUpdate, db: Database, user: CurrentUser):
    project = get_owned_project(project_id, db, user.id)
    asset_ids = {track.asset_id for track in payload.tracks if track.asset_id is not None}
    if asset_ids:
        owned_ids = set(
            db.scalars(select(Asset.id).where(Asset.id.in_(asset_ids), Asset.user_id == user.id)).all()
        )
        if owned_ids != asset_ids:
            raise HTTPException(status_code=404, detail="One or more assets were not found")

    db.query(MediaTrack).filter(MediaTrack.project_id == project.id).delete(synchronize_session=False)
    tracks = [
        MediaTrack(project_id=project.id, **track.model_dump())
        for track in payload.tracks
    ]
    db.add_all(tracks)
    project.editor_settings = {"aspect_ratio": payload.aspect_ratio}
    db.commit()
    for track in tracks:
        db.refresh(track)
    return TimelineResponse(
        project_id=project.id,
        aspect_ratio=payload.aspect_ratio,
        tracks=[TimelineTrackResponse.model_validate(track) for track in tracks],
    )
